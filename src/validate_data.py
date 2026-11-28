"""Automatic checks on the generated Kopi Kipi data.

Run from the repository root after the generator:
    python -m src.validate_data

Writes results/data_checks.csv and prints a short review summary.
Exits with an error if any check fails.
"""

import sys

import numpy as np
import pandas as pd

from src.generate_data import CONTROL_FLAGS
from src.utils import DATA_PROCESSED, DATA_RAW, RESULTS, load_config


def _load(cfg):
    store = {p: pd.read_csv(DATA_PROCESSED / f"kopikipi_{p}_daily.csv", parse_dates=["date"], index_col="date")
             for p in cfg["platforms"]}
    sku = {p: pd.read_csv(DATA_RAW / f"kopikipi_{p}_daily_sku.csv", parse_dates=["date"]) for p in cfg["platforms"]}
    truth = pd.read_csv(DATA_PROCESSED / "kopikipi_truth.csv", parse_dates=["date"])
    params = pd.read_csv(DATA_PROCESSED / "kopikipi_truth_params.csv")
    cal = pd.read_csv(DATA_PROCESSED / "kopikipi_calendar.csv", parse_dates=["date"], index_col="date")
    return store, sku, truth, params, cal


def run_checks(cfg) -> pd.DataFrame:
    store, sku, truth, params, cal = _load(cfg)
    checks = []

    def add(name, value, expected, ok):
        checks.append({"check": name, "value": value, "expected": expected, "pass": bool(ok)})

    n_days = (pd.Timestamp(cfg["period"]["end"]) - pd.Timestamp(cfg["period"]["start"])).days + 1
    for p in cfg["platforms"]:
        s, k = store[p], sku[p]
        mcfg = cfg["media"][p]
        t = truth[truth.platform == p].set_index("date")

        add(f"{p}: days covered", len(s), n_days, len(s) == n_days)
        add(f"{p}: no missing values (store, SKU)", int(s.isna().sum().sum() + k.isna().sum().sum()), 0,
            s.isna().sum().sum() + k.isna().sum().sum() == 0)
        media_cols = list(mcfg)
        neg = int((s[["gmv"] + media_cols] < 0).sum().sum() + (k[["gmv", "units"]] < 0).sum().sum())
        add(f"{p}: no negative GMV, spend or units", neg, 0, neg == 0)

        # SKU rows add up to store GMV
        diff = (k.groupby("date")["gmv"].sum() - s["gmv"]).abs().max()
        add(f"{p}: SKU GMV sums to store GMV (max abs diff, Rp)", round(diff, 2), "< 1", diff < 1)

        # truth components add up to GMV
        comp_cols = [c for c in t.columns if c not in ("platform", "gmv")]
        tdiff = (t[comp_cols].sum(axis=1) - t["gmv"]).abs().max()
        add(f"{p}: truth components sum to GMV (max abs diff, Rp)", round(tdiff, 2), "< 1", tdiff < 1)

        # true and dashboard ROAS hit targets
        for ch, m in mcfg.items():
            row = params[(params.platform == p) & (params.channel == ch)].iloc[0]
            if m["type"] == "ad":
                add(f"{p}: {ch} true ROAS", round(row.true_roas, 3), m["target_roas"],
                    abs(row.true_roas - m["target_roas"]) < 1e-6)
                add(f"{p}: {ch} dashboard ROAS", round(row.dashboard_roas, 3), m["dashboard_roas"],
                    abs(row.dashboard_roas - m["dashboard_roas"]) < 1e-6)
                add(f"{p}: {ch} dashboard ROAS > true ROAS", round(row.dashboard_roas / row.true_roas, 2),
                    "> 1", row.dashboard_roas > row.true_roas)
            else:
                mean_incr = t[f"media_{ch}"].mean()
                add(f"{p}: {ch} mean incremental GMV per day", round(mean_incr), m["target_incremental_gmv"],
                    abs(mean_incr - m["target_incremental_gmv"]) < 1)

        dash_cols = [c for c in s.columns if c.startswith("dashboard_gmv_")]
        over = int((s[dash_cols].sum(axis=1) > s["gmv"]).sum())
        add(f"{p}: days where platform-attributed GMV > total GMV", over, 0, over == 0)

        # plain-day scale (first 90 days)
        flags = [f for f in CONTROL_FLAGS if f in s.columns]
        plain = (s[flags].sum(axis=1) == 0) & (s["flash_sale"] == 0) & \
                (cal.loc[s.index, "promo_period"] == "aon")
        first = s.index < s.index[0] + pd.Timedelta(days=90)
        expected_plain = (t.loc[plain & first, comp_cols].drop(columns="noise").sum(axis=1)).mean()
        target = cfg["baseline"][p]["target_plain_day_gmv"]
        add(f"{p}: expected plain-day GMV, first 90 days", round(expected_plain), target,
            abs(expected_plain / target - 1) < 0.01)

        # noise level
        sd = (t["noise"] / (t["gmv"] - t["noise"])).std()
        add(f"{p}: noise as share of expected GMV (sd)", round(sd, 4), cfg["noise_sd"], abs(sd - cfg["noise_sd"]) < 0.01)

        # SKU mix after all launches, non-twin days
        late = k[(k.date >= "2026-06-01")]
        late = late[~late.date.isin(cal.index[cal.twin_date == 1])]
        mix = late.groupby("sku")["gmv"].sum() / late["gmv"].sum()
        cfg_mix = pd.Series({x["sku"]: x[f"share_{p}"] for x in cfg["skus"]})
        gap = (mix - cfg_mix).abs().max()
        add(f"{p}: SKU GMV mix vs config (max abs gap, non-twin days since Jun 2026)", round(gap, 4), "< 0.01",
            gap < 0.01)

        # no SKU sold at a loss before ads, even after its share of affiliate commission
        loss = int((k["contribution_before_ads"] <= 0).sum())
        add(f"{p}: SKU-days with contribution before ads <= 0", loss, 0, loss == 0)
        loss_aff = int((k["contribution_before_ads"] - k["affiliate_commission"] <= 0).sum())
        add(f"{p}: SKU-days loss-making after affiliate commission", loss_aff, 0, loss_aff == 0)

        # deliberate variation is present
        if p == "shopee":
            off = s.loc["2025-10-01":"2025-10-28", "shopee_shop_live_ads"].sum()
            add("shopee: shop+live ads switched off 1-28 Oct 2025 (spend)", off, 0, off == 0)
            dbl = s.loc["2025-08-01":"2025-09-15", "shopee_auto_ads"].mean() / \
                s.loc["2025-07-25":"2025-07-31", "shopee_auto_ads"].mean()
            add("shopee: auto ads doubled Aug-mid Sep 2025 (ratio vs last week of Jul)", round(dbl, 2), "~2",
                1.7 < dbl < 2.3)
        else:
            off = s.loc["2026-01-05":"2026-01-25", "tiktok_live_gmv_max"].sum()
            add("tiktok: LIVE GMV Max off 5-25 Jan 2026 (spend)", off, 0, off == 0)
            live_days = (s["tiktok_live_gmv_max"] > 0).mean() * 7
            add("tiktok: LIVE GMV Max active days per week", round(live_days, 2), "~4", 3.3 < live_days < 4.7)

        # campaign flags and discount are not perfectly collinear
        corr = s["twin_date"].corr(s["discount_pct"])
        add(f"{p}: corr(twin_date, discount_pct)", round(corr, 3), "< 0.95", corr < 0.95)
        corr = s["payday"].corr(s["discount_pct"])
        add(f"{p}: corr(payday, discount_pct)", round(corr, 3), "< 0.95", corr < 0.95)

    return pd.DataFrame(checks)


def summary(cfg) -> pd.DataFrame:
    store, sku, truth, params, _ = _load(cfg)
    rows = []
    for p in cfg["platforms"]:
        s, t = store[p], truth[truth.platform == p]
        ads = [c for c, m in cfg["media"][p].items() if m["type"] == "ad"]
        aff = [c for c, m in cfg["media"][p].items() if m["type"] == "affiliate"][0]
        gmv = s["gmv"].sum()
        media_share = t[[f"media_{c}" for c in ads]].sum().sum() / gmv
        ctrl_share = t[[c for c in t.columns if c.startswith("ctrl_")]].sum().sum() / gmv
        rows.append({
            "platform": p,
            "mean_daily_gmv": round(s["gmv"].mean()),
            "gmv_2025": round(s.loc["2025", "gmv"].sum()),
            "growth_last90_vs_first90": round(s["gmv"].iloc[-90:].mean() / s["gmv"].iloc[:90].mean() - 1, 3),
            "max_daily_gmv": round(s["gmv"].max()),
            "ad_spend_pct_of_gmv": round(s[ads].sum().sum() / gmv, 4),
            "share_gmv_from_ads": round(media_share, 4),
            "share_gmv_from_affiliate": round(t[f"media_{aff}"].sum() / gmv, 4),
            "share_gmv_from_controls": round(ctrl_share, 4),
            "share_gmv_from_baseline": round((t["baseline"].sum() + t["seasonality"].sum()) / gmv, 4),
            "mean_orders_per_day": round(s["orders"].mean()),
            "contribution_before_ads_pct": round(
                (gmv - s[["hpp_cost", "platform_fees", "packing_cost"]].sum().sum()) / gmv, 4),
        })
    return pd.DataFrame(rows)


def main() -> None:
    cfg = load_config()
    checks = run_checks(cfg)
    RESULTS.mkdir(exist_ok=True)
    checks.to_csv(RESULTS / "data_checks.csv", index=False)
    summ = summary(cfg)
    summ.to_csv(RESULTS / "data_summary.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_colwidth", 80):
        print(checks.to_string(index=False))
        print()
        print(summ.T.to_string())
    failed = checks[~checks["pass"]]
    if len(failed):
        print(f"\n{len(failed)} check(s) FAILED")
        sys.exit(1)
    print(f"\nAll {len(checks)} checks passed.")


if __name__ == "__main__":
    main()
