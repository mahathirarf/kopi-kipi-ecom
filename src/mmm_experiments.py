"""Part 2 add-ons: a simulated Shopee spend experiment and common-mistake models.

Usage (from repo root, after `python -m src.mmm`):
    python -m src.mmm_experiments

1. Experiment. What if Kopi Kipi had run a 12-week test on Shopee (1 Aug - 23 Oct 2026)?
   Each week, each Shopee ad channel is set to 0x, 1x or 2x its planned spend (four weeks
   of each, in an independent random order per channel), on every day that is not a
   twin date or the two days around it. GMV is recomputed with the TRUE ad response from
   the answer key, so the only thing that changes is the ad effect. The model is refitted
   on this data.
2. Mistake (TikTok, where the correct model is well identified): no campaign flags.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.generate_data import geometric_adstock
from src.mmm import AD_CHANNELS, CONTROLS, DATA, L_MAX, MODELS, RESULTS, SEED, fit, load_platform
from src.mmm_analysis import logistic

EXPERIMENT_START, EXPERIMENT_WEEKS = "2026-08-01", 12
LEVELS = (0.0, 1.0, 2.0)
CAMPAIGN_FLAGS = ["twin_date", "pre_campaign", "post_campaign"]


def true_contribution(channel: str, x: np.ndarray) -> np.ndarray:
    t = pd.read_csv(DATA / "kopikipi_truth_params.csv").set_index("channel").loc[channel]
    return t["beta"] * logistic(t["lam"] * geometric_adstock(x / t["x_max"], t["alpha"], L_MAX))


def experiment_schedule(seed: int = SEED) -> pd.DataFrame:
    """Weekly spend multiplier per Shopee ad channel (balanced, independent random order)."""
    rng = np.random.default_rng(seed)
    weeks = pd.date_range(EXPERIMENT_START, periods=EXPERIMENT_WEEKS, freq="7D")
    per_level = EXPERIMENT_WEEKS // len(LEVELS)
    sched = {ch: rng.permutation(np.repeat(LEVELS, per_level)) for ch in AD_CHANNELS["shopee"]}
    return pd.DataFrame(sched, index=weeks).rename_axis("week_start")


def experiment_data(seed: int = SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Shopee daily data as if the experiment had been run. Returns (data, schedule)."""
    df = load_platform("shopee")
    sched = experiment_schedule(seed)
    week = pd.cut(df["date"], bins=list(sched.index) + [sched.index[-1] + pd.Timedelta(days=7)],
                  right=False, labels=False)
    in_test = week.notna() & (df[CAMPAIGN_FLAGS].sum(axis=1) == 0)
    out = df.copy()
    out["experiment_day"] = in_test.astype(int)
    for ch in AD_CHANNELS["shopee"]:
        mult = np.where(in_test, sched[ch].to_numpy()[week.fillna(0).astype(int)], 1.0)
        out[ch] = np.round(df[ch] * mult)
        out["gmv"] += true_contribution(ch, out[ch].to_numpy()) - true_contribution(ch, df[ch].to_numpy())
    return out, sched


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    MODELS.mkdir(exist_ok=True)

    exp, sched = experiment_data()
    exp.drop(columns="trend").to_csv(DATA / "kopikipi_shopee_daily_experiment.csv", index=False)
    sched.to_csv(RESULTS / "part2_experiment_schedule.csv")
    mmm, _ = fit("shopee", df=exp)
    mmm.idata.to_netcdf(MODELS / "mmm_shopee_experiment.nc")
    print("experiment fitted")

    no_flags = [c for c in CONTROLS["tiktok"] if c not in CAMPAIGN_FLAGS + ["payday", "mid_month"]]
    mmm, _ = fit("tiktok", controls=no_flags)
    mmm.idata.to_netcdf(MODELS / "mmm_tiktok_no_campaign_flags.nc")
    print("no-flags fitted")


if __name__ == "__main__":
    main()
