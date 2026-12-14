"""Part 3: forecasting with the MMM, rolling backtest and a plain time-series benchmark.

Usage (from repo root):
    python -m src.forecast backtest     # ~12 minutes on 2 cores: 3 folds x 2 platforms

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

from src.mmm import PLATFORMS, RESULTS, fit, load_platform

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


def main() -> None:
    task = sys.argv[1] if len(sys.argv) > 1 else "backtest"
    RESULTS.mkdir(exist_ok=True)
    if task == "backtest":
        daily, metrics = run_backtest()
        daily.to_csv(RESULTS / "part3_backtest_daily.csv", index=False)
        metrics.to_csv(RESULTS / "part3_backtest_metrics.csv", index=False)
        print(metrics.round(3).to_string())


if __name__ == "__main__":
    main()
