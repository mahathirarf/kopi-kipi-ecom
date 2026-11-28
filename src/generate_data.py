"""Generate the Kopi Kipi synthetic data world from config/kopikipi_config.yaml.

Run from the repository root:
    python -m src.generate_data

Outputs
    data/raw/kopikipi_<platform>_daily_sku.csv   daily sales and costs per SKU (Part 1)
    data/processed/kopikipi_<platform>_daily.csv store-level model input (Part 2)
    data/processed/kopikipi_calendar.csv         calendar and promo schedule, data period
    data/processed/kopikipi_calendar_forecast.csv calendar and promo plan, Dec 2026 forecast (Part 3)
    data/processed/kopikipi_truth.csv            true daily GMV components (answer key)
    data/processed/kopikipi_truth_params.csv     true media parameters and ROAS
    results/data_checks.csv                      automatic checks (see src/validate_data.py)

Store GMV model per platform (Rp per day, additive):
    gmv = baseline (trend) + seasonality + sum(control effects)
          + sum(beta_c * saturation(adstock(scaled x_c))) + noise
"""

import numpy as np
import pandas as pd

from src.unit_economics import order_fees, promo_price
from src.utils import DATA_PROCESSED, DATA_RAW, load_config

CONTROL_FLAGS = ["twin_date", "pre_campaign", "post_campaign", "payday", "mid_month", "ramadan", "weekend"]


# --------------------------------------------------------------------------- calendar & promo
def build_calendar(cfg: dict) -> pd.DataFrame:
    dates = pd.date_range(cfg["period"]["start"], cfg["period"]["end"], freq="D")
    cal = pd.DataFrame(index=pd.Index(dates, name="date"))
    c = cfg["controls"]["calendar"]
    day, month = cal.index.day, cal.index.month

    twin = (day == month).astype(int)
    cal["twin_date"] = twin
    pre = np.zeros(len(cal), dtype=int)
    post = np.zeros(len(cal), dtype=int)
    idx = np.flatnonzero(twin)
    for i in idx:
        pre[max(i - c["pre_campaign_days"], 0):i] = 1
        post[i + 1:i + 1 + c["post_campaign_days"]] = 1
    cal["pre_campaign"] = pre * (1 - twin)
    cal["post_campaign"] = post * (1 - twin) * (1 - cal["pre_campaign"].to_numpy())
    start_d, end_d = c["payday_window"]
    cal["payday"] = ((day >= start_d) | (day <= end_d)).astype(int)
    cal["mid_month"] = (day == c["mid_month_day"]).astype(int)
    ram = np.zeros(len(cal), dtype=int)
    for a, b in c["ramadan"]:
        ram |= ((cal.index >= a) & (cal.index <= b)).astype(int)
    cal["ramadan"] = ram
    cal["weekend"] = (cal.index.day_of_week >= 5).astype(int)
    # payday window id: windows start on the 25th and run to the 2nd
    pw_month = (cal.index - pd.Timedelta(days=c["payday_window"][1])).to_period("M")
    cal["payday_window_id"] = np.where(cal["payday"] == 1, pw_month.astype(str), "")
    return cal


def promo_schedule(cal: pd.DataFrame, cfg: dict, rng: np.random.Generator) -> pd.DataFrame:
    pr = cfg["controls"]["promo"]
    sc = cfg["promo_scenarios"]
    n = len(cal)
    period = np.array(["aon"] * n, dtype=object)
    disc = np.full(n, sc["aon"]["discount_pct"])
    vouch = np.full(n, sc["aon"]["voucher_pct"])

    windows = [w for w in cal["payday_window_id"].unique() if w]
    with_disc = set(rng.choice(windows, size=round(len(windows) * pr["payday_discount_share"]), replace=False))
    pay = cal["payday"].to_numpy() == 1
    pay_disc = pay & cal["payday_window_id"].isin(with_disc).to_numpy()
    period[pay] = "payday_voucher_only"
    vouch[pay] = sc["payday"]["voucher_pct"]
    period[pay_disc] = "payday"
    disc[pay_disc] = sc["payday"]["discount_pct"]

    brand = cal.index.isin(pd.to_datetime(pr["brand_days"]))
    period[brand] = "brand_day"
    disc[brand] = pr["brand_day_discount"]
    vouch[brand] = sc["double_date"]["voucher_pct"]

    twin = cal["twin_date"].to_numpy() == 1
    period[twin] = "double_date"
    disc[twin] = sc["double_date"]["discount_pct"]
    vouch[twin] = sc["double_date"]["voucher_pct"]
    low = cal.index.isin(pd.to_datetime(pr["low_discount_twin_dates"]))
    period[low] = "double_date_low"
    disc[low] = pr["low_twin_discount"]
    vouch[low] = sc["payday"]["voucher_pct"]

    out = pd.DataFrame({"promo_period": period, "discount_pct": disc, "voucher_pct": vouch}, index=cal.index)
    campaign = twin | brand | (cal["pre_campaign"].to_numpy() == 1)
    out["is_campaign"] = campaign.astype(int)
    return out


def flash_sales(cal: pd.DataFrame, campaign: np.ndarray, cfg: dict, rng: np.random.Generator) -> np.ndarray:
    p = cfg["controls"]["promo"]["flash_sales_per_week"] / 7
    prob = np.where(campaign == 1, 0.05, p)
    return (rng.random(len(cal)) < prob).astype(int)


# --------------------------------------------------------------------------- media transforms
def geometric_adstock(x: np.ndarray, alpha: float, l_max: int) -> np.ndarray:
    w = alpha ** np.arange(l_max)
    w = w / w.sum()
    return np.convolve(x, w)[: len(x)]


def logistic_saturation(x: np.ndarray, lam: float) -> np.ndarray:
    return (1 - np.exp(-lam * x)) / (1 + np.exp(-lam * x))


def media_response(x: np.ndarray, alpha: float, lam: float, l_max: int) -> np.ndarray:
    """PyMC-Marketing order: max-abs scale -> adstock -> saturation (values in [0, 1))."""
    scaled = x / x.max() if x.max() > 0 else x
    return logistic_saturation(geometric_adstock(scaled, alpha, l_max), lam)


# --------------------------------------------------------------------------- spend patterns
def _blocks(n: int, block_days, rng) -> np.ndarray:
    ids, i, k = np.zeros(n, dtype=int), 0, 0
    while i < n:
        length = int(rng.integers(block_days[0], block_days[1] + 1))
        ids[i:i + length] = k
        i, k = i + length, k + 1
    return ids


def _in(index: pd.DatetimeIndex, period) -> np.ndarray:
    return ((index >= period[0]) & (index <= period[1]))


def media_activity(cal: pd.DataFrame, platform: str, cfg: dict, rng: np.random.Generator) -> pd.DataFrame:
    sp = cfg["spend_patterns"]
    n, idx = len(cal), cal.index
    t = np.linspace(0, 1, n)
    out = pd.DataFrame(index=idx)
    twin, pre = cal["twin_date"].to_numpy(), cal["pre_campaign"].to_numpy()

    def campaign_mult(m: dict) -> np.ndarray:
        mult = np.ones(n)
        mult = np.where(cal["payday"] == 1, m.get("payday", 1.0), mult)
        if "mid_month" in m:
            mult = np.where(cal["mid_month"] == 1, m["mid_month"], mult)
        mult = np.where(pre == 1, m.get("pre_campaign", 1.0), mult)
        mult = np.where(twin == 1, m.get("twin_date", 1.0), mult)
        return mult

    def affiliate(p: dict) -> np.ndarray:
        rate = p["start_rate"] + (p["end_rate"] - p["start_rate"]) * t
        upcoming = np.zeros(n, dtype=bool)
        for i in np.flatnonzero(twin):
            upcoming[max(i - p["pre_campaign_days"], 0):i + 1] = True
        rate = np.where(upcoming, rate * p["pre_campaign_multiplier"], rate)
        return rng.poisson(rate).astype(float)

    if platform == "shopee":
        p = sp["shopee_gmv_max"]
        levels = rng.uniform(*p["level_range"], size=n)
        level = levels[_blocks(n, p["block_days"], rng)]
        out["shopee_gmv_max"] = level * campaign_mult(p["multipliers"]) * rng.lognormal(0, p["noise"], n)

        p = sp["shopee_auto_ads"]
        steps = np.array(p["budget_steps"])
        budget = rng.choice(steps, size=n)[_blocks(n, p["block_days"], rng)]
        dbl = _in(idx, p["doubled_period"])
        budget = np.where(dbl, 2 * budget[np.argmax(dbl) - 1], budget)   # double the budget running before
        out["shopee_auto_ads"] = budget * rng.uniform(*p["utilisation"], n)

        p = sp["shopee_shop_live_ads"]
        live = p["level"] * rng.lognormal(0, p["noise"], n)
        out["shopee_shop_live_ads"] = np.where(_in(idx, p["off_period"]), 0.0, live)

        out["shopee_affiliate_videos"] = affiliate(sp["shopee_affiliate_videos"])
    else:
        p = sp["tiktok_product_gmv_max"]
        level = p["start_level"] + (p["end_level"] - p["start_level"]) * t
        level = np.where(_in(idx, p["scale_up_period"]), level * p["scale_up_factor"], level)
        out["tiktok_product_gmv_max"] = level * campaign_mult(p["multipliers"]) * rng.lognormal(0, p["noise"], n)

        p = sp["tiktok_live_gmv_max"]
        live_day = rng.random(n) < p["live_days_per_week"] / 7
        live_day |= twin == 1
        spend = rng.uniform(*p["level_range"], n)
        out["tiktok_live_gmv_max"] = np.where(live_day & ~_in(idx, p["off_period"]), spend, 0.0)

        out["tiktok_affiliate_videos"] = affiliate(sp["tiktok_affiliate_videos"])
    return out.round(0)


# --------------------------------------------------------------------------- store GMV
def seasonality(index: pd.DatetimeIndex) -> np.ndarray:
    """Fixed yearly pattern (Fourier order 2), scaled to roughly [-1, 1]."""
    doy = 2 * np.pi * index.day_of_year.to_numpy() / 365.25
    s = 0.6 * np.sin(doy) + 0.4 * np.cos(doy) + 0.3 * np.sin(2 * doy) - 0.2 * np.cos(2 * doy)
    return s / np.abs(s).max()


def store_gmv(cal, promo, flash, media, platform, cfg, rng):
    eff = cfg["controls"]["effects"][platform]
    base_cfg = cfg["baseline"][platform]
    mcfg = cfg["media"][platform]
    l_max = cfg["media"]["l_max"]
    n = len(cal)
    comp = pd.DataFrame(index=cal.index)

    for flag in CONTROL_FLAGS:
        comp[f"ctrl_{flag}"] = cal[flag].to_numpy() * eff[flag]
    comp["ctrl_discount"] = promo["discount_pct"].to_numpy() * 100 * eff["discount_per_pct"]
    comp["ctrl_voucher"] = promo["voucher_pct"].to_numpy() * 100 * eff["voucher_per_pct"]
    comp["ctrl_flash_sale"] = flash * eff["flash_sale"]

    params = []
    for ch, m in mcfg.items():
        x = media[ch].to_numpy()
        resp = media_response(x, m["alpha"], m["lam"], l_max)
        if m["type"] == "ad":
            beta = m["target_roas"] * x.sum() / resp.sum()
        else:
            beta = m["target_incremental_gmv"] * n / resp.sum()
        comp[f"media_{ch}"] = beta * resp
        params.append({"platform": platform, "channel": ch, "type": m["type"], "alpha": m["alpha"],
                       "lam": m["lam"], "l_max": l_max, "beta": beta, "x_max": x.max()})

    # intercept so a "plain" day (no flags, weekday, AON promo) in the first 90 days hits the target
    plain = (cal[CONTROL_FLAGS].sum(axis=1).to_numpy() == 0) & (flash == 0) & \
            (promo["promo_period"].to_numpy() == "aon")
    first = np.arange(n) < 90
    other = comp.sum(axis=1).to_numpy()
    trend = np.linspace(0, 1, n)
    base_factor = 1 + base_cfg["growth_2y"] * trend
    seas_factor = base_cfg["seasonality_amplitude"] * seasonality(cal.index)
    sel = plain & first
    intercept = (base_cfg["target_plain_day_gmv"] - other[sel].mean()) / (base_factor + seas_factor)[sel].mean()
    comp.insert(0, "baseline", intercept * base_factor)
    comp.insert(1, "seasonality", intercept * seas_factor)

    expected = comp.sum(axis=1).to_numpy()
    comp["noise"] = rng.normal(0, cfg["noise_sd"], n) * expected
    comp["gmv"] = comp.sum(axis=1)
    return comp, pd.DataFrame(params)


def dashboard_attribution(comp, media, platform, cfg):
    """Platform-attributed GMV per channel: incremental GMV plus a claimed share of other sales."""
    mcfg = cfg["media"][platform]
    ads = [c for c, m in mcfg.items() if m["type"] == "ad"]
    incr_ads = comp[[f"media_{c}" for c in ads]].sum(axis=1).to_numpy()
    claimable = comp["gmv"].to_numpy() - incr_ads
    out, theta = pd.DataFrame(index=comp.index), {}
    for ch, m in mcfg.items():
        incr = comp[f"media_{ch}"].to_numpy()
        if m["type"] == "ad":
            x = media[ch].to_numpy()
            w = x / x.mean()
            theta[ch] = (m["dashboard_roas"] * x.sum() - incr.sum()) / (claimable * w).sum()
            out[f"dashboard_gmv_{ch}"] = incr + theta[ch] * claimable * w
        else:
            out[f"dashboard_gmv_{ch}"] = incr * m["attributed_multiplier"]
    return out, theta


# --------------------------------------------------------------------------- SKU split and costs
def sku_daily(cal, promo, comp, dash, media, platform, cfg, rng):
    skus = cfg["skus"]
    fees = cfg["fees"][platform]
    pct = sum(f["rate"] for f in fees.values() if f.get("used") and "rate" in f)
    packing = fees["packing_material"]
    aff_rate = cfg["affiliate_commission"][platform]
    mix = cfg["sku_mix"]
    beans_map = {round(float(k), 4): v for k, v in cfg["controls"]["promo"]["beans_discount_map"].items()}
    gmv_max_ch = "shopee_gmv_max" if platform == "shopee" else "tiktok_product_gmv_max"
    aff_ch = f"{platform}_affiliate_videos"

    n, k = len(cal), len(skus)
    share = np.array([s[f"share_{platform}"] for s in skus])
    launched = np.array([[d >= pd.Timestamp(s["launch"]) for s in skus] for d in cal.index])
    six = np.array([s["category"] == "Bundle" for s in skus])
    w = np.tile(share, (n, 1)) * launched
    w[cal["twin_date"].to_numpy() == 1] *= np.where(six, mix["six_pack_twin_date_multiplier"], 1.0)
    w = w / w.sum(axis=1, keepdims=True)
    noisy = np.vstack([rng.dirichlet(row * mix["daily_concentration"] + 1e-9) for row in w])
    noisy = noisy * launched
    noisy = noisy / noisy.sum(axis=1, keepdims=True)

    spend_w = np.array([cfg["gmv_max_spend_weight"].get(s["sku"], 1.0) for s in skus])
    spend_mix = noisy * spend_w
    spend_mix = spend_mix / spend_mix.sum(axis=1, keepdims=True)
    conv = np.array([cfg["gmv_max_dashboard_multiplier"].get(s["sku"], 1.0) for s in skus])
    dash_mix = (0.5 * spend_mix + 0.5 * noisy) * conv
    dash_mix = dash_mix / dash_mix.sum(axis=1, keepdims=True)

    gmv = comp["gmv"].to_numpy()[:, None] * noisy
    disc_store = promo["discount_pct"].to_numpy()
    vouch = promo["voucher_pct"].to_numpy()
    rows = []
    for j, s in enumerate(skus):
        if s["category"] == "Beans":
            d = np.array([beans_map.get(round(float(x), 4), x / 2) for x in disc_store])
        else:
            d = disc_store
        shown = np.array([promo_price(s["price"], x) for x in d])
        net = shown * (1 - vouch)
        units = gmv[:, j] / net
        orders = units / s["units_per_order"]
        fixed_platform = order_fees(fees, s["heavy"]) - (packing["per_order_heavy"] if s["heavy"] else packing["per_order"])
        pack_rp = packing["per_order_heavy"] if s["heavy"] else packing["per_order"]
        aff_gmv = dash[f"dashboard_gmv_{aff_ch}"].to_numpy() * noisy[:, j]
        df = pd.DataFrame({
            "date": cal.index, "platform": platform, "sku": s["sku"], "sku_name": s["name"],
            "harga_asli": s["price"], "discount_pct": d, "promo_price": shown, "voucher_pct": vouch,
            "net_price": net, "gmv": gmv[:, j], "units": units, "orders": orders,
            "hpp_cost": units * s["hpp"],
            "platform_fees": gmv[:, j] * pct + orders * fixed_platform,
            "packing_cost": orders * pack_rp,
            "discount_cost": units * (s["price"] - shown),
            "voucher_cost": units * shown * vouch,
            "affiliate_gmv_attributed": aff_gmv,
            "affiliate_commission": aff_gmv * aff_rate,
            "gmv_max_spend": media[gmv_max_ch].to_numpy() * spend_mix[:, j],
            "gmv_max_dashboard_gmv": dash[f"dashboard_gmv_{gmv_max_ch}"].to_numpy() * dash_mix[:, j],
        })
        df["contribution_before_ads"] = df["gmv"] - df["hpp_cost"] - df["platform_fees"] - df["packing_cost"]
        rows.append(df[launched[:, j]])
    out = pd.concat(rows, ignore_index=True)
    money = [c for c in out.columns if c not in ("date", "platform", "sku", "sku_name", "discount_pct", "voucher_pct")]
    out[money] = out[money].round(2)
    return out.sort_values(["date", "sku"]).reset_index(drop=True)


# --------------------------------------------------------------------------- main
def generate(cfg: dict) -> dict:
    rng = np.random.default_rng(cfg["seed"])
    cal = build_calendar(cfg)
    promo = promo_schedule(cal, cfg, rng)
    result = {"calendar": cal.join(promo), "store": {}, "sku": {}, "truth": [], "params": []}
    for platform in cfg["platforms"]:
        flash = flash_sales(cal, promo["is_campaign"].to_numpy(), cfg, rng)
        media = media_activity(cal, platform, cfg, rng)
        comp, params = store_gmv(cal, promo, flash, media, platform, cfg, rng)
        dash, theta = dashboard_attribution(comp, media, platform, cfg)
        sku = sku_daily(cal, promo, comp, dash, media, platform, cfg, rng)

        store = pd.DataFrame(index=cal.index)
        store["gmv"] = comp["gmv"]
        for ch in cfg["media"][platform]:
            store[ch] = media[ch]
        for flag in CONTROL_FLAGS:
            if platform == "shopee" and flag == "mid_month":
                continue
            store[flag] = cal[flag]
        store["discount_pct"] = promo["discount_pct"]
        store["voucher_pct"] = promo["voucher_pct"]
        store["flash_sale"] = flash
        daily = sku.groupby("date")[["units", "orders", "hpp_cost", "platform_fees", "packing_cost",
                                     "discount_cost", "voucher_cost", "affiliate_commission"]].sum()
        store = store.join(daily)
        aff = f"{platform}_affiliate_videos"
        store["affiliate_sample_cost"] = media[aff] * cfg["media"][platform][aff]["sample_cost_per_video"]
        store = store.join(dash)

        truth = comp.copy()
        truth.insert(0, "platform", platform)
        mcfg = cfg["media"][platform]
        params["theta_dashboard"] = params["channel"].map(theta)
        params["total_activity"] = params["channel"].map({c: media[c].sum() for c in mcfg})
        params["incremental_gmv"] = params["channel"].map({c: comp[f"media_{c}"].sum() for c in mcfg})
        params["dashboard_gmv"] = params["channel"].map({c: dash[f"dashboard_gmv_{c}"].sum() for c in mcfg})
        is_ad = params["type"] == "ad"
        params["true_roas"] = np.where(is_ad, params["incremental_gmv"] / params["total_activity"], np.nan)
        params["dashboard_roas"] = np.where(is_ad, params["dashboard_gmv"] / params["total_activity"], np.nan)
        aff_cost = store["affiliate_commission"].sum() + store["affiliate_sample_cost"].sum()
        params["affiliate_incremental_gmv_per_cost"] = np.where(
            is_ad, np.nan, params["incremental_gmv"] / aff_cost)
        result["store"][platform] = store.round(2)
        result["sku"][platform] = sku
        result["truth"].append(truth.round(2))
        result["params"].append(params)
    result["truth"] = pd.concat(result["truth"]).fillna(0.0)

    # Part 3: calendar and promo plan for the forecast horizon (every payday window gets its discount)
    fcfg = {**cfg, "period": cfg["forecast_period"],
            "controls": {**cfg["controls"], "promo": {**cfg["controls"]["promo"], "payday_discount_share": 1.0}}}
    fcal = build_calendar(fcfg)
    result["calendar_forecast"] = fcal.join(promo_schedule(fcal, fcfg, np.random.default_rng(cfg["seed"])))
    result["params"] = pd.concat(result["params"], ignore_index=True)
    return result


def main() -> None:
    cfg = load_config()
    res = generate(cfg)
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    for platform in cfg["platforms"]:
        res["sku"][platform].to_csv(DATA_RAW / f"kopikipi_{platform}_daily_sku.csv", index=False)
        res["store"][platform].to_csv(DATA_PROCESSED / f"kopikipi_{platform}_daily.csv")
    res["calendar"].to_csv(DATA_PROCESSED / "kopikipi_calendar.csv")
    res["calendar_forecast"].to_csv(DATA_PROCESSED / "kopikipi_calendar_forecast.csv")
    res["truth"].to_csv(DATA_PROCESSED / "kopikipi_truth.csv")
    res["params"].to_csv(DATA_PROCESSED / "kopikipi_truth_params.csv", index=False)
    print("Saved raw and processed data.")


if __name__ == "__main__":
    main()
