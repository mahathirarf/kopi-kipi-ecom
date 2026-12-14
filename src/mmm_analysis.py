"""Turn fitted MMM traces into business answers (Part 2).

Everything here works on the saved traces in models/mmm_<platform>.nc, so the notebook
does not need to refit. Run `python -m src.mmm` first.

Response curve at a steady daily level x (normalised geometric adstock keeps a constant
input unchanged):  incremental GMV per day = beta * y_scale * logistic(lam * x / x_scale)
"""
from __future__ import annotations

import arviz as az
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from src.mmm import AD_CHANNELS, CHANNELS, CONTROLS, MODELS, PLATFORMS, hdi, load_platform

CHANNEL_NAMES = {
    "shopee_gmv_max": "Shopee GMV Max",
    "shopee_auto_ads": "Shopee auto ads",
    "shopee_shop_live_ads": "Shopee shop + live ads",
    "shopee_affiliate_videos": "Shopee affiliate videos",
    "tiktok_product_gmv_max": "TikTok Product GMV Max",
    "tiktok_live_gmv_max": "TikTok LIVE GMV Max",
    "tiktok_affiliate_videos": "TikTok affiliate videos",
}
RECENT_DAYS = 90          # "current" budget = average of the last 90 days


def platform_of(channel: str) -> str:
    return channel.split("_")[0]


def logistic(x):
    return (1 - np.exp(-x)) / (1 + np.exp(-x))


class Fitted:
    """Posterior draws and data for one platform."""

    def __init__(self, platform: str, tag: str = "", df: pd.DataFrame | None = None):
        """tag selects a variant trace, e.g. tag='experiment' -> models/mmm_shopee_experiment.nc."""
        self.platform = platform
        self.idata = az.from_netcdf(MODELS / f"mmm_{platform}{'_' + tag if tag else ''}.nc")
        self.df = load_platform(platform) if df is None else df
        cd = self.idata.constant_data
        self.y_scale = float(cd["target_scale"])
        self.x_scale = pd.Series(cd["channel_scale"].values, index=CHANNELS[platform])
        post = self.idata.posterior
        stack = lambda v: v.stack(sample=("chain", "draw")).transpose("sample", ...).values
        self.beta = pd.DataFrame(stack(post["saturation_beta"]), columns=CHANNELS[platform])
        self.lam = pd.DataFrame(stack(post["saturation_lam"]), columns=CHANNELS[platform])
        self.channel_contrib = stack(post["channel_contribution"]) * self.y_scale   # (sample, date, channel)
        self.control_contrib = stack(post["control_contribution"]) * self.y_scale   # (sample, date, control)
        self.fourier = stack(post["yearly_seasonality_contribution"]) * self.y_scale
        self.intercept = stack(post["intercept_contribution"]) * self.y_scale
        self.controls = list(post["control_contribution"].coords["control"].values)

    def response(self, channel: str, x) -> np.ndarray:
        """Incremental GMV per day at steady daily level x, shape (sample, len(x))."""
        x = np.atleast_1d(np.asarray(x, float))
        b = self.beta[channel].to_numpy()[:, None]
        lam = self.lam[channel].to_numpy()[:, None]
        return b * self.y_scale * logistic(lam * x[None, :] / self.x_scale[channel])

    def marginal(self, channel: str, x, eps: float = 0.01) -> np.ndarray:
        """Extra GMV from one more rupiah (or video) at level x, shape (sample, len(x))."""
        x = np.atleast_1d(np.asarray(x, float))
        h = np.maximum(x * eps, 1.0)
        return (self.response(channel, x + h) - self.response(channel, x - h)) / (2 * h)

    def current_level(self, channel: str) -> float:
        return float(self.df[channel].tail(RECENT_DAYS).mean())


def load_all() -> dict[str, Fitted]:
    return {p: Fitted(p) for p in PLATFORMS}


# --------------------------------------------------------------------------- margins
def daily_cm(df: pd.DataFrame) -> np.ndarray:
    """Contribution margin before ads per day (same definition as Part 1: no affiliate commission)."""
    return ((df["gmv"] - df["hpp_cost"] - df["platform_fees"] - df["packing_cost"]) / df["gmv"]).to_numpy()


def channel_bep(f: Fitted) -> pd.Series:
    """Break-even ROAS for the sales each channel actually drives.

    Ads push harder on campaign days when margins are thin, so each channel's BEP is
    1 / (margin weighted by that channel's incremental GMV per day).
    """
    cm = daily_cm(f.df)
    w = f.channel_contrib.mean(0)                       # (date, channel)
    cm_ch = (w * cm[:, None]).sum(0) / w.sum(0)
    return pd.Series(1 / cm_ch, index=CHANNELS[f.platform])


# --------------------------------------------------------------------------- headline tables
def decomposition(f: Fitted, freq: str = "W") -> pd.DataFrame:
    """Posterior-mean GMV split into business drivers, summed by `freq` (Rupiah)."""
    ctrl = pd.DataFrame(f.control_contrib.mean(0), columns=f.controls)
    ch = pd.DataFrame(f.channel_contrib.mean(0), columns=CHANNELS[f.platform])
    out = pd.DataFrame({
        "Baseline": f.intercept.mean() + ctrl["trend"] + f.fourier.mean(0) + ctrl["weekend"],
        "Campaign days": ctrl[[c for c in ["twin_date", "pre_campaign", "post_campaign", "payday",
                                            "mid_month", "ramadan"] if c in ctrl]].sum(1),
        "Promo (discount, voucher, flash sale)": ctrl[["discount_pct", "voucher_pct", "flash_sale"]].sum(1),
        "Ads": ch[AD_CHANNELS[f.platform]].sum(1),
        "Affiliate": ch[f"{f.platform}_affiliate_videos"],
    })
    out.index = f.df["date"]
    out["Actual GMV"] = f.df["gmv"].to_numpy()
    return out.resample(freq).sum()


def channel_summary(fits: dict[str, Fitted]) -> pd.DataFrame:
    """Dashboard vs incremental return, BEP, P(profitable), marginal ROAS and a verdict."""
    rows = []
    for p, f in fits.items():
        bep = channel_bep(f)
        n = len(f.df)
        for ch in CHANNELS[p]:
            incr = f.channel_contrib[:, :, CHANNELS[p].index(ch)].sum(1)       # per sample
            ad = ch in AD_CHANNELS[p]
            cost = f.df[ch].sum() if ad else (f.df["affiliate_commission"].sum() + f.df["affiliate_sample_cost"].sum())
            roas = incr / cost
            lo, hi = hdi(roas)
            lvl = f.current_level(ch)
            m = f.marginal(ch, lvl)[:, 0]
            if not ad:  # per video -> per rupiah of affiliate cost per video
                cost_per_video = cost / f.df[ch].sum()
                m = m / cost_per_video
            mlo, mhi = hdi(m)
            dash = f.df[f"dashboard_gmv_{ch}"].sum() / cost
            p_prof = float((roas > bep[ch]).mean())
            rows.append({
                "platform": p, "channel": ch, "name": CHANNEL_NAMES[ch], "type": "ad" if ad else "affiliate",
                "cost_total": cost, "share_of_gmv": incr.mean() / f.df["gmv"].sum(),
                "incremental_gmv_per_day": incr.mean() / n,
                "dashboard_roas": dash, "roas_mean": roas.mean(), "roas_hdi_3": lo, "roas_hdi_97": hi,
                "bep_roas": bep[ch], "p_above_bep": p_prof,
                "current_daily_level": lvl,
                "marginal_roas_mean": m.mean(), "marginal_hdi_3": mlo, "marginal_hdi_97": mhi,
                "p_marginal_above_bep": float((m > bep[ch]).mean()),
                "verdict": verdict(p_prof, float((m > bep[ch]).mean())),
            })
    return pd.DataFrame(rows)


def verdict(p_profitable: float, p_marginal: float, sure: float = 0.8) -> str:
    """Decision rule (probabilities from the posterior, 80% = 'confident enough')."""
    if p_profitable >= sure:
        return "Scale up" if p_marginal >= sure else "Keep (near saturation)"
    if p_profitable <= 1 - sure:
        return "Cut or fix"
    return "Test first"


# --------------------------------------------------------------------------- budget reallocation
def reallocate(fits: dict[str, Fitted], bounds: tuple[float, float] = (0.5, 2.0),
               n_samples: int = 1000, seed: int = 42,
               current: dict[str, float] | None = None,
               total_factor: float = 1.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Move the same total daily ad budget across the five ad channels to maximise contribution.

    Objective: posterior-mean contribution = sum over channels of BEP-margin x incremental GMV.
    Each channel stays within `bounds` x its current level (a realistic step, not a jump).
    Affiliate activity is held fixed. `total_factor` scales the total budget (1.3 = +30%).
    Returns (allocation table, per-sample outcome).
    """
    rng = np.random.default_rng(seed)
    chans = [(p, c) for p in PLATFORMS for c in AD_CHANNELS[p]]
    cur = np.array([current[c] if current else fits[p].current_level(c) for p, c in chans])
    margin = np.array([1 / channel_bep(fits[p])[c] for p, c in chans])
    idx = {p: rng.choice(len(fits[p].beta), n_samples, replace=False) for p in PLATFORMS}

    def outcome(x):  # (sample, channel) incremental GMV per day
        return np.column_stack([fits[p].response(c, x[i])[idx[p], 0] for i, (p, c) in enumerate(chans)])

    def neg_profit(z):  # z = spend as a multiple of the current level (well-scaled for the solver)
        return -(outcome(z * cur) * margin).sum(1).mean() / 1e6

    total = cur.sum()
    res = minimize(neg_profit, np.full(len(cur), total_factor), method="SLSQP", bounds=[bounds] * len(cur),
                   constraints=[{"type": "eq", "fun": lambda z: (z * cur).sum() / total - total_factor}],
                   options={"maxiter": 500, "ftol": 1e-12})
    new = res.x * cur
    g0, g1 = outcome(cur), outcome(new)
    alloc = pd.DataFrame({
        "platform": [p for p, _ in chans], "channel": [c for _, c in chans],
        "name": [CHANNEL_NAMES[c] for _, c in chans],
        "current_daily_spend": cur, "new_daily_spend": new, "change_pct": new / cur - 1,
        "current_incr_gmv_per_day": g0.mean(0), "new_incr_gmv_per_day": g1.mean(0),
    })
    per_sample = pd.DataFrame({
        "delta_gmv_per_day": (g1 - g0).sum(1),
        "delta_contribution_per_day": ((g1 - g0) * margin).sum(1),
    })
    return alloc, per_sample


# --------------------------------------------------------------------------- answer key
def true_response(channel: str, x) -> np.ndarray:
    """Incremental GMV per day at steady daily level x under the TRUE parameters (answer key)."""
    from src.mmm import DATA
    t = pd.read_csv(DATA / "kopikipi_truth_params.csv").set_index("channel").loc[channel]
    return t["beta"] * logistic(t["lam"] * np.asarray(x, float) / t["x_max"])


def true_outcome(alloc: pd.DataFrame, fits: dict[str, Fitted]) -> dict:
    """What a reallocation would really do to GMV and contribution per day, per the answer key."""
    margin = np.array([1 / channel_bep(fits[p])[c] for p, c in zip(alloc["platform"], alloc["channel"])])
    d = np.array([true_response(c, n) - true_response(c, o) for c, o, n in
                  zip(alloc["channel"], alloc["current_daily_spend"], alloc["new_daily_spend"])])
    return {"delta_gmv_per_day": float(d.sum()), "delta_contribution_per_day": float((d * margin).sum())}


# --------------------------------------------------------------------------- GMV Max targets
PERIODS = ["Normal day", "Payday", "Days around twin dates", "Double date"]
PERIOD_BEP_SCENARIO = {"Normal day": "aon", "Payday": "payday", "Days around twin dates": "aon",
                       "Double date": "double_date"}


def promo_period(df: pd.DataFrame) -> np.ndarray:
    """Label each day: double date, the two days before/after it, payday window, or a normal day."""
    return np.select(
        [df["twin_date"] == 1, (df["pre_campaign"] == 1) | (df["post_campaign"] == 1), df["payday"] == 1],
        ["Double date", "Days around twin dates", "Payday"], "Normal day")


def gmv_max_targets(f: Fitted, channel: str, bep: pd.DataFrame) -> pd.DataFrame:
    """Dashboard inflation factor and GMV Max target ROAS per promo period.

    inflation factor = dashboard ROAS / incremental ROAS on the same days (ratio of totals);
    the 94% interval comes from the posterior samples of incremental sales.
    target = break-even ROAS of that period (Part 1, platform level) x inflation factor.
    `bep` is results/part1_platform_bep_roas.csv.
    """
    per = promo_period(f.df)
    i = CHANNELS[f.platform].index(channel)
    bep_p = bep[bep["platform"] == f.platform].set_index("scenario")["bep_roas"]
    rows = []
    for p in PERIODS:
        m = per == p
        spend = f.df.loc[m, channel].sum()
        dash = f.df.loc[m, f"dashboard_gmv_{channel}"].sum()
        incr = f.channel_contrib[:, m, i].sum(1)
        factor = dash / incr
        lo, hi = hdi(factor)
        be = float(bep_p[PERIOD_BEP_SCENARIO[p]])
        point = (dash / spend) / (incr.mean() / spend)
        rows.append({
            "platform": f.platform, "channel": channel, "period": p, "days": int(m.sum()),
            "dashboard_roas": dash / spend, "incremental_roas": incr.mean() / spend,
            "inflation_factor": point, "factor_hdi_3": lo, "factor_hdi_97": hi,
            "break_even_roas": be, "gmv_max_target_roas": be * point,
            "target_hdi_3": be * lo, "target_hdi_97": be * hi,
        })
    return pd.DataFrame(rows)
