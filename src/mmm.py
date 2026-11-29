"""Store-level Marketing Mix Model (Part 2): one PyMC-Marketing model per platform.

Usage (from repo root):
    python -m src.mmm                # fit both platforms, write results/part2_*.csv
    python -m src.mmm --quick        # fewer draws, for a smoke test

The model mirrors the data-generating process on purpose (geometric adstock, l_max 21,
logistic saturation, max-abs scaling) so the parameter-recovery check is a fair test.
Fitted InferenceData is saved to models/ (git-ignored, ~tens of MB); every number the
notebook reports is also written to results/ as CSV.
"""
from __future__ import annotations

import argparse
import warnings
from pathlib import Path

import arviz as az
import numpy as np
import pandas as pd
from pymc_marketing.mmm import MMM, GeometricAdstock, LogisticSaturation

from src.utils import ROOT

warnings.filterwarnings("ignore", category=FutureWarning)

DATA = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
MODELS = ROOT / "models"

PLATFORMS = ("shopee", "tiktok")
L_MAX = 21
SEED = 42

CHANNELS = {
    "shopee": ["shopee_gmv_max", "shopee_auto_ads", "shopee_shop_live_ads", "shopee_affiliate_videos"],
    "tiktok": ["tiktok_product_gmv_max", "tiktok_live_gmv_max", "tiktok_affiliate_videos"],
}
AD_CHANNELS = {p: [c for c in chs if not c.endswith("affiliate_videos")] for p, chs in CHANNELS.items()}

BASE_CONTROLS = ["twin_date", "pre_campaign", "post_campaign", "payday", "ramadan", "weekend",
                 "discount_pct", "voucher_pct", "flash_sale", "trend"]
CONTROLS = {"shopee": BASE_CONTROLS, "tiktok": BASE_CONTROLS[:4] + ["mid_month"] + BASE_CONTROLS[4:]}


def hdi(x: np.ndarray, prob: float = 0.94) -> tuple[float, float]:
    """Narrowest interval holding `prob` of the samples (highest density interval)."""
    x = np.sort(np.asarray(x).ravel())
    k = int(np.floor(prob * len(x)))
    widths = x[k:] - x[: len(x) - k]
    i = int(np.argmin(widths))
    return float(x[i]), float(x[i + k])


def load_platform(platform: str) -> pd.DataFrame:
    df = pd.read_csv(DATA / f"kopikipi_{platform}_daily.csv", parse_dates=["date"])
    df["trend"] = np.linspace(0, 1, len(df))
    return df


def build_mmm(platform: str, controls: list[str] | None = None, channels: list[str] | None = None) -> MMM:
    """PyMC-Marketing defaults for priors; only the structure is chosen here."""
    return MMM(
        date_column="date",
        target_column="gmv",
        channel_columns=channels if channels is not None else CHANNELS[platform],
        control_columns=controls if controls is not None else CONTROLS[platform],
        adstock=GeometricAdstock(l_max=L_MAX),
        saturation=LogisticSaturation(),
        yearly_seasonality=2,
    )


def fit(platform: str, draws: int = 1000, tune: int = 1000, chains: int = 4,
        controls: list[str] | None = None, df: pd.DataFrame | None = None,
        channels: list[str] | None = None) -> tuple[MMM, pd.DataFrame]:
    df = load_platform(platform) if df is None else df
    mmm = build_mmm(platform, controls, channels)
    cols = ["date", *mmm.channel_columns, *mmm.control_columns]
    mmm.fit(df[cols], df["gmv"], draws=draws, tune=tune, chains=chains, cores=min(chains, 2),
            target_accept=0.9, random_seed=SEED, progressbar=False)
    mmm.sample_posterior_predictive(df[cols], extend_idata=True, combined=True,
                                    random_seed=SEED, progressbar=False)
    return mmm, df


# --------------------------------------------------------------------------- summaries
def channel_contributions(mmm: MMM) -> "az.InferenceData":
    """Posterior channel contributions in Rupiah, dims (chain, draw, date, channel)."""
    post = mmm.idata.posterior
    return post["channel_contribution"] * float(mmm.scalers["_target"])


def roas_table(mmm: MMM, df: pd.DataFrame, platform: str) -> pd.DataFrame:
    """Incremental return per channel over the whole period with 94% HDI.

    Ads: incremental GMV / spend (= true ROAS). Affiliate: incremental GMV per live video.
    """
    contrib = channel_contributions(mmm).sum("date")
    rows = []
    for ch in CHANNELS[platform]:
        total = contrib.sel(channel=ch).values.ravel()
        activity = df[ch].sum()
        ratio = total / activity
        lo, hi = hdi(ratio)
        rows.append({
            "platform": platform, "channel": ch,
            "type": "ad" if ch in AD_CHANNELS[platform] else "affiliate",
            "activity_total": activity,
            "incremental_gmv_mean": total.mean(),
            "incremental_gmv_per_day": total.mean() / len(df),
            "return_mean": ratio.mean(), "return_hdi_3": lo, "return_hdi_97": hi,
            "dashboard_gmv": df[f"dashboard_gmv_{ch}"].sum(),
            "dashboard_return": df[f"dashboard_gmv_{ch}"].sum() / activity,
        })
    return pd.DataFrame(rows)


def param_table(mmm: MMM, platform: str) -> pd.DataFrame:
    """Posterior adstock alpha and saturation lambda per channel, with 94% HDI."""
    post = mmm.idata.posterior
    rows = []
    for name, var in [("alpha", "adstock_alpha"), ("lam", "saturation_lam")]:
        for ch in CHANNELS[platform]:
            v = post[var].sel(channel=ch).values.ravel()
            lo, hi = hdi(v)
            rows.append({"platform": platform, "channel": ch, "param": name,
                         "mean": v.mean(), "hdi_3": lo, "hdi_97": hi})
    return pd.DataFrame(rows)


def diagnostics(mmm: MMM, df: pd.DataFrame, platform: str) -> dict:
    idata = mmm.idata
    summ = az.summary(idata, var_names=["intercept_contribution", "adstock_alpha", "saturation_lam",
                                        "saturation_beta", "gamma_control", "y_sigma"])
    y = df["gmv"].to_numpy()
    pp = idata.posterior_predictive["y"]  # stored on the scaled axis
    pred = pp.mean([d for d in pp.dims if d != "date"]).values * float(mmm.scalers["_target"])
    mape = np.mean(np.abs(pred - y) / y)
    r2 = 1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)
    return {"platform": platform,
            "divergences": int(idata.sample_stats["diverging"].sum()),
            "max_rhat": float(summ["r_hat"].max()),
            "min_ess_bulk": float(summ["ess_bulk"].min()),
            "in_sample_mape": mape, "in_sample_r2": r2}


def recovery_table(roas: pd.DataFrame, params: pd.DataFrame) -> pd.DataFrame:
    """Compare posterior estimates with the answer key from the generator."""
    truth = pd.read_csv(DATA / "kopikipi_truth_params.csv")
    truth["true_return"] = np.where(truth["type"] == "ad", truth["true_roas"],
                                    truth["incremental_gmv"] / truth["total_activity"])
    rows = []
    for _, t in truth.iterrows():
        r = roas[roas["channel"] == t["channel"]].iloc[0]
        rows.append({"channel": t["channel"], "metric": "return", "true": t["true_return"],
                     "mean": r["return_mean"], "hdi_3": r["return_hdi_3"], "hdi_97": r["return_hdi_97"]})
        for prm in ("alpha", "lam"):
            q = params[(params["channel"] == t["channel"]) & (params["param"] == prm)].iloc[0]
            rows.append({"channel": t["channel"], "metric": prm, "true": t[prm],
                         "mean": q["mean"], "hdi_3": q["hdi_3"], "hdi_97": q["hdi_97"]})
    out = pd.DataFrame(rows)
    out["inside_hdi"] = (out["true"] >= out["hdi_3"]) & (out["true"] <= out["hdi_97"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    kw = dict(draws=300, tune=300, chains=2) if args.quick else {}

    RESULTS.mkdir(exist_ok=True)
    MODELS.mkdir(exist_ok=True)
    roas, params, diag = [], [], []
    for platform in PLATFORMS:
        mmm, df = fit(platform, **kw)
        mmm.idata.to_netcdf(MODELS / f"mmm_{platform}.nc")
        roas.append(roas_table(mmm, df, platform))
        params.append(param_table(mmm, platform))
        diag.append(diagnostics(mmm, df, platform))
        print(platform, diag[-1])
    suffix = "_quick" if args.quick else ""
    pd.concat(roas).to_csv(RESULTS / f"part2_channel_roas{suffix}.csv", index=False)
    pd.concat(params).to_csv(RESULTS / f"part2_params{suffix}.csv", index=False)
    pd.DataFrame(diag).to_csv(RESULTS / f"part2_diagnostics{suffix}.csv", index=False)
    recovery_table(pd.concat(roas), pd.concat(params)).to_csv(
        RESULTS / f"part2_recovery{suffix}.csv", index=False)


if __name__ == "__main__":
    main()
