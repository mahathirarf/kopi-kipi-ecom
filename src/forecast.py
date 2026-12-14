"""Part 3: forecasting with the MMM, rolling backtest and a plain time-series benchmark.

Usage (from repo root):
    python -m src.forecast backtest     # ~10 minutes on 2 cores: 3 folds x 2 platforms
    python -m src.forecast december     # ~5 minutes: December 2026 forecast, 4 budget scenarios

Rolling backtest with a one-month horizon, the way a seller plans: at the end of each
month, refit on everything so far and forecast the next month.
    fold 1: train to 31 Aug 2026 -> forecast September (9.9)
    fold 2: train to 30 Sep 2026 -> forecast October   (10.10)
    fold 3: train to 31 Oct 2026 -> forecast November  (11.11, data ends 28 Nov)
The MMM gets the actual spend and promo calendar of the forecast month (those are
planned in advance); the benchmark (ETS) only sees past GMV. Shopee uses the original
data, not the experiment data, because the simulated experiment ran Aug-Oct.
"""
from __future__ import annotations

import sys
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.exponential_smoothing.ets import ETSModel

from src.mmm import AD_CHANNELS, CHANNELS, DATA, L_MAX, PLATFORMS, RESULTS, fit, load_platform

warnings.filterwarnings("ignore")

FOLDS = [("2026-08-31", "2026-09-01", "2026-09-30"),
         ("2026-09-30", "2026-10-01", "2026-10-31"),
         ("2026-10-31", "2026-11-01", "2026-11-30")]
INTERVAL = 0.94


# --------------------------------------------------------------------------- MMM
def mmm_forecast(mmm, test: pd.DataFrame) -> np.ndarray:
    """Posterior predictive daily GMV (Rupiah) for the test days, shape (sample, day).

    Uses the last 21 training days so the adstock carry-over continues into the forecast.
    """
    cols = ["date", *mmm.channel_columns, *mmm.control_columns]
    pp = mmm.sample_posterior_predictive(test[cols], extend_idata=False, combined=True,
                                         include_last_observations=True, progressbar=False,
                                         random_seed=42)
    y = pp["y"].transpose("sample", "date").values
    scale = float(mmm.scalers["_target"])
    if np.nanmedian(y) < 50:          # predictions returned on the scaled axis
        y = y * scale
    return y


# --------------------------------------------------------------------------- ETS
def ets_forecast(train: pd.Series, horizon: int) -> pd.DataFrame:
    """Plain exponential smoothing: additive error, damped trend, weekly seasonality.

    Only the past GMV series goes in: no calendar, promo or spend.
    """
    model = ETSModel(train.astype(float).reset_index(drop=True), error="add", trend="add",
                     damped_trend=True, seasonal="add", seasonal_periods=7)
    res = model.fit(disp=False)
    pred = res.get_prediction(start=len(train), end=len(train) + horizon - 1)
    sf = pred.summary_frame(alpha=1 - INTERVAL)
    return pd.DataFrame({"mean": sf["mean"].to_numpy(), "lo": sf["pi_lower"].to_numpy(),
                         "hi": sf["pi_upper"].to_numpy()})


# --------------------------------------------------------------------------- backtest
def run_backtest() -> tuple[pd.DataFrame, pd.DataFrame]:
    daily = []
    for platform in PLATFORMS:
        df = load_platform(platform)
        for k, (cut, start, end) in enumerate(FOLDS, 1):
            train = df[df["date"] <= cut].copy()
            test = df[(df["date"] >= start) & (df["date"] <= end)].copy()
            mmm, _ = fit(platform, df=train)
            y = mmm_forecast(mmm, test)
            lo, hi = np.percentile(y, [(1 - INTERVAL) / 2 * 100, (1 + INTERVAL) / 2 * 100], axis=0)
            ets = ets_forecast(train["gmv"], len(test))
            daily.append(pd.DataFrame({
                "platform": platform, "fold": k, "date": test["date"].to_numpy(),
                "twin_date": test["twin_date"].to_numpy(), "actual": test["gmv"].to_numpy(),
                "mmm_mean": y.mean(0), "mmm_lo": lo, "mmm_hi": hi,
                "mmm_month_lo": np.percentile(y.sum(1), 3), "mmm_month_hi": np.percentile(y.sum(1), 97),
                "ets_mean": ets["mean"].to_numpy(), "ets_lo": ets["lo"].to_numpy(), "ets_hi": ets["hi"].to_numpy(),
            }))
            print(f"{platform} fold {k} done", flush=True)
    daily = pd.concat(daily, ignore_index=True)
    return daily, backtest_metrics(daily)


def backtest_metrics(daily: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (platform, fold), g in daily.groupby(["platform", "fold"]):
        month = pd.Timestamp(g["date"].iloc[0]).strftime("%b %Y")
        for model in ("mmm", "ets"):
            err = g[f"{model}_mean"] - g["actual"]
            ape = (err.abs() / g["actual"])
            dd = g["twin_date"] == 1
            rows.append({
                "platform": platform, "fold": fold, "month": month, "model": model.upper(),
                "actual_month": g["actual"].sum(), "forecast_month": g[f"{model}_mean"].sum(),
                "month_error_pct": g[f"{model}_mean"].sum() / g["actual"].sum() - 1,
                "daily_mape": ape.mean(),
                "daily_mape_excl_double_date": ape[~dd].mean(),
                "double_date_error_pct": (g.loc[dd, f"{model}_mean"].sum() / g.loc[dd, "actual"].sum() - 1) if dd.any() else np.nan,
                "coverage_94": ((g["actual"] >= g[f"{model}_lo"]) & (g["actual"] <= g[f"{model}_hi"])).mean(),
            })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- December scenarios
FORECAST_START, FORECAST_END = "2026-11-29", "2026-12-31"    # data ends 28 Nov; report 1-31 Dec
PLAN_FROM = "2026-09-01"                                      # "business as usual" = last 3 months
SCENARIOS = {"Business as usual": None, "Reallocation": 1.0, "Scale up (+30%)": 1.3, "Cut (-30%)": 0.7}
FLASH_SALE_RATE = (1.5 / 7, 0.05)                              # expected flash sales per day: normal, campaign


def day_type(df: pd.DataFrame) -> np.ndarray:
    return np.select([df["twin_date"] == 1, df["pre_campaign"] == 1, df["post_campaign"] == 1,
                      df["payday"] == 1, df.get("mid_month", pd.Series(0, index=df.index)) == 1],
                     ["double date", "pre", "post", "payday", "mid-month"], "normal")


def bau_plan(platform: str, cal: pd.DataFrame) -> pd.DataFrame:
    """Business-as-usual December plan: each channel's average daily level per day type, Sep-Nov 2026.

    Uses the original data for both platforms (the Shopee experiment is not business as usual).
    """
    hist = load_platform(platform)
    hist = hist[hist["date"] >= PLAN_FROM]
    lvl = hist.assign(day_type=day_type(hist)).groupby("day_type")[CHANNELS[platform]].mean()
    types = day_type(cal)
    plan = pd.DataFrame({ch: lvl[ch].reindex(types).fillna(lvl.loc["normal", ch]).to_numpy()
                         for ch in CHANNELS[platform]})
    plan.insert(0, "date", cal["date"].to_numpy())
    return plan


def scenario_multipliers(fits_for_alloc: dict) -> pd.DataFrame:
    """Spend multiplier per ad channel and scenario, from the Part 2 budget optimiser."""
    from src.mmm_analysis import reallocate
    current = {c: load_platform(p)[c].tail(90).mean() for p in PLATFORMS for c in AD_CHANNELS[p]}
    rows = []
    for name, factor in SCENARIOS.items():
        if factor is None:
            mult = {c: 1.0 for c in current}
        else:
            alloc, _ = reallocate(fits_for_alloc, current=current, total_factor=factor)
            mult = dict(zip(alloc["channel"], alloc["new_daily_spend"] / alloc["current_daily_spend"]))
        rows += [{"scenario": name, "channel": c, "multiplier": m} for c, m in mult.items()]
    return pd.DataFrame(rows)


def forecast_inputs(platform: str, cal: pd.DataFrame, plan: pd.DataFrame, n_hist: int) -> pd.DataFrame:
    X = cal[["date", "twin_date", "pre_campaign", "post_campaign", "payday", "mid_month", "ramadan",
             "weekend", "discount_pct", "voucher_pct"]].copy()
    X["flash_sale"] = np.where(cal["is_campaign"] == 1, FLASH_SALE_RATE[1], FLASH_SALE_RATE[0])
    X["trend"] = (n_hist + np.arange(len(X))) / (n_hist - 1)       # continues the 0..1 training trend
    for ch in CHANNELS[platform]:
        X[ch] = plan[ch].to_numpy()
    return X


def _raw_season(idx: pd.DatetimeIndex) -> np.ndarray:
    d = 2 * np.pi * idx.day_of_year.to_numpy() / 365.25
    return 0.6 * np.sin(d) + 0.4 * np.cos(d) + 0.3 * np.sin(2 * d) - 0.2 * np.cos(2 * d)


def true_december(platform: str, X: pd.DataFrame, cfg: dict) -> np.ndarray:
    """Expected daily GMV under the answer key (no noise), continuing the generator past 28 Nov."""
    from src.generate_data import CONTROL_FLAGS, geometric_adstock
    truth = pd.read_csv(DATA / "kopikipi_truth.csv")
    truth = truth[truth["platform"] == platform].reset_index(drop=True)
    tp = pd.read_csv(DATA / "kopikipi_truth_params.csv").set_index("channel")
    eff, base = cfg["controls"]["effects"][platform], cfg["baseline"][platform]
    n_hist = len(truth)
    intercept = truth["baseline"].iloc[0]
    t = (n_hist + np.arange(len(X))) / (n_hist - 1)
    # generator's yearly pattern, normalised over a full year as in the 2-year history
    s = _raw_season(pd.DatetimeIndex(X["date"])) / np.abs(_raw_season(pd.date_range("2025-01-01", "2025-12-31"))).max()
    gmv = intercept * (1 + base["growth_2y"] * t) + intercept * base["seasonality_amplitude"] * s
    for flag in CONTROL_FLAGS:
        gmv += X[flag].to_numpy() * eff[flag]
    gmv += X["discount_pct"].to_numpy() * 100 * eff["discount_per_pct"]
    gmv += X["voucher_pct"].to_numpy() * 100 * eff["voucher_per_pct"]
    gmv += X["flash_sale"].to_numpy() * eff["flash_sale"]
    hist = load_platform(platform)
    for ch in CHANNELS[platform]:
        x = np.concatenate([hist[ch].to_numpy(), X[ch].to_numpy()])
        r = tp.loc[ch]
        a = geometric_adstock(x / r["x_max"], r["alpha"], L_MAX)
        gmv += (r["beta"] * (1 - np.exp(-r["lam"] * a)) / (1 + np.exp(-r["lam"] * a)))[-len(X):]
    return gmv


def run_december() -> dict:
    import yaml
    from src.mmm import ROOT
    from src.mmm_analysis import Fitted
    cfg = yaml.safe_load(open(ROOT / "config" / "kopikipi_config.yaml"))
    cal = pd.read_csv(DATA / "kopikipi_calendar_forecast.csv", parse_dates=["date"])
    cal = cal[(cal["date"] >= FORECAST_START) & (cal["date"] <= FORECAST_END)].reset_index(drop=True)
    bep = pd.read_csv(RESULTS / "part1_platform_bep_roas.csv")

    exp = pd.read_csv(DATA / "kopikipi_shopee_daily_experiment.csv", parse_dates=["date"])
    exp["trend"] = np.linspace(0, 1, len(exp))
    mult = scenario_multipliers({"shopee": Fitted("shopee", "experiment", exp), "tiktok": Fitted("tiktok")})

    train = {"shopee": exp, "tiktok": load_platform("tiktok")}     # Shopee: model refitted after the experiment
    daily, plans = [], []
    for platform in PLATFORMS:
        mmm, _ = fit(platform, df=train[platform])
        cm = bep[bep["platform"] == platform].set_index("scenario")["cm_pct_weighted"]
        margin = cm.reindex(cal["promo_period"]).to_numpy()
        base_plan = bau_plan(platform, cal)
        dec = (cal["date"] >= "2026-12-01").to_numpy()
        bau_total = base_plan.loc[dec, AD_CHANNELS[platform]].to_numpy().sum()
        for name in SCENARIOS:
            plan = base_plan.copy()
            m = mult[mult["scenario"] == name].set_index("channel")["multiplier"]
            for ch in AD_CHANNELS[platform]:
                plan[ch] = plan[ch] * m[ch]
            X = forecast_inputs(platform, cal, plan, len(train[platform]))
            cols = ["date", *mmm.channel_columns, *mmm.control_columns]
            pp = mmm.sample_posterior_predictive(X[cols], extend_idata=False, combined=True,
                                                 include_last_observations=True, progressbar=False,
                                                 var_names=["y", "channel_contribution"], random_seed=42)
            scale = float(mmm.scalers["_target"])
            keep = np.isin(pd.DatetimeIndex(pp["date"].values), pd.DatetimeIndex(X["date"]))
            y = pp["y"].transpose("sample", "date").values[:, keep] * scale
            ads = pp["channel_contribution"].sel(channel=AD_CHANNELS[platform]).sum("channel") \
                .transpose("sample", "date").values[:, keep] * scale
            spend = plan[AD_CHANNELS[platform]].sum(axis=1).to_numpy()
            truth = true_december(platform, X, cfg)
            daily.append(pd.DataFrame({
                "platform": platform, "scenario": name, "date": X["date"].to_numpy(),
                "promo_period": cal["promo_period"].to_numpy(), "margin": margin, "ad_spend": spend,
                "gmv_mean": y.mean(0), "gmv_lo": np.percentile(y, 3, 0), "gmv_hi": np.percentile(y, 97, 0),
                "ad_gmv_mean": ads.mean(0), "true_gmv": truth}))
            plans.append(plan.assign(platform=platform, scenario=name))
            np.save(RESULTS / f".tmp_{platform}_{name[:4]}_y.npy", y[:, dec])
            np.save(RESULTS / f".tmp_{platform}_{name[:4]}_ads.npy", ads[:, dec])
        print(platform, "done", flush=True)
    return {"daily": pd.concat(daily, ignore_index=True), "plans": pd.concat(plans, ignore_index=True), "mult": mult}


def scenario_summary(daily: pd.DataFrame) -> pd.DataFrame:
    """December totals per scenario (both platforms), change vs business as usual with 94% ranges.

    Changes are computed sample by sample from the ad contributions, so model noise that is the
    same in every scenario cancels out. Contribution = GMV x margin (Part 1) - ad spend.
    """
    d = daily[daily["date"] >= "2026-12-01"]
    out = []
    base = {}
    for name in SCENARIOS:
        tot_gmv, tot_ads_contrib, spend, true_gmv, true_contrib = 0, 0, 0, 0, 0
        for platform in PLATFORMS:
            g = d[(d["platform"] == platform) & (d["scenario"] == name)]
            y = np.load(RESULTS / f".tmp_{platform}_{name[:4]}_y.npy")
            ads = np.load(RESULTS / f".tmp_{platform}_{name[:4]}_ads.npy")
            m = g["margin"].to_numpy()
            tot_gmv = tot_gmv + y.sum(1)
            tot_ads_contrib = tot_ads_contrib + (ads * m).sum(1)
            spend += g["ad_spend"].sum()
            true_gmv += g["true_gmv"].sum()
            true_contrib += (g["true_gmv"] * m).sum() - g["ad_spend"].sum()
        ads_gmv = sum(np.load(RESULTS / f".tmp_{p}_{name[:4]}_ads.npy").sum(1) for p in PLATFORMS)
        if name == "Business as usual":
            base = {"ads_gmv": ads_gmv, "ads_contrib": tot_ads_contrib, "spend": spend,
                    "true_gmv": true_gmv, "true_contrib": true_contrib}
        dg = ads_gmv - base["ads_gmv"]
        dc = (tot_ads_contrib - spend) - (base["ads_contrib"] - base["spend"])
        out.append({
            "scenario": name, "ad_spend": spend,
            "gmv_mean": tot_gmv.mean(), "gmv_lo": np.percentile(tot_gmv, 3), "gmv_hi": np.percentile(tot_gmv, 97),
            "delta_gmv_mean": dg.mean(), "delta_gmv_lo": np.percentile(dg, 3), "delta_gmv_hi": np.percentile(dg, 97),
            "delta_contribution_mean": dc.mean(), "delta_contribution_lo": np.percentile(dc, 3),
            "delta_contribution_hi": np.percentile(dc, 97), "p_contribution_above_bau": float((dc > 0).mean()),
            "true_gmv": true_gmv, "true_delta_gmv": true_gmv - base["true_gmv"],
            "true_delta_contribution": true_contrib - base["true_contrib"],
        })
    return pd.DataFrame(out)


def main() -> None:
    task = sys.argv[1] if len(sys.argv) > 1 else "backtest"
    RESULTS.mkdir(exist_ok=True)
    if task == "backtest":
        daily, metrics = run_backtest()
        daily.to_csv(RESULTS / "part3_backtest_daily.csv", index=False)
        metrics.to_csv(RESULTS / "part3_backtest_metrics.csv", index=False)
        print(metrics.round(3).to_string())
    elif task == "december":
        res = run_december()
        res["daily"].to_csv(RESULTS / "part3_december_daily.csv", index=False)
        res["plans"].to_csv(RESULTS / "part3_december_spend_plans.csv", index=False)
        res["mult"].to_csv(RESULTS / "part3_scenario_multipliers.csv", index=False)
        summ = scenario_summary(res["daily"])
        summ.to_csv(RESULTS / "part3_scenarios.csv", index=False)
        for f in RESULTS.glob(".tmp_*.npy"):
            f.unlink()
        print(summ.round(0).to_string())


if __name__ == "__main__":
    main()
