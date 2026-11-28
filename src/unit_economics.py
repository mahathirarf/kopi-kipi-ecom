"""Promo plan, unit economics and break-even ROAS per SKU per platform.

Definitions (per unit, in Rp):
    list_price      = harga asli (crossed-out price)
    promo_price     = list_price x (1 - store discount), rounded to Rp100
                      -> the price shown in the promo plan (AON / payday / double date)
    net_price       = promo_price x (1 - seller voucher)
                      -> what the buyer pays; the same base as platform GMV/ROAS
    platform_fees   = percentage fees on net_price (with per-item caps)
                      + fixed per-order fees / units_per_order
                      (fixed fees include packing material, a seller cost)
    contribution    = net_price - hpp - platform_fees
    cm_pct          = contribution / net_price
    bep_roas        = 1 / cm_pct   (GMV per Rp 1 of ad spend needed to break even)

Ad-driven sales do not pay affiliate commission, so break-even ROAS for ads uses
the direct contribution. The margin on affiliate sales is reported separately.

Run from the repository root:
    python -m src.unit_economics
"""

import math

import pandas as pd

from src.utils import RESULTS, load_config


def promo_price(list_price: float, discount_pct: float) -> float:
    """Round half up to Rp100, like Excel's ROUND (Python's round() rounds half to even)."""
    return math.floor(list_price * (1 - discount_pct) / 100 + 0.5 + 1e-9) * 100


def discount_for(sku: dict, scenario: str, promo: dict) -> float:
    """Store discount for a SKU in a promo period (per-SKU override if set)."""
    return sku.get("promo_discount", {}).get(scenario, promo["discount_pct"])


def _pct_fee(net_price: float, fee: dict) -> float:
    amount = net_price * fee["rate"]
    cap = fee.get("cap_item")
    return min(amount, cap) if cap else amount


def _pct_fees(platform_fees: dict) -> dict:
    return {k: f for k, f in platform_fees.items() if f.get("used") and "rate" in f}


def order_fees(platform_fees: dict, heavy: bool) -> float:
    """Fixed Rp per order from the fees marked as used."""
    total = 0.0
    for fee in platform_fees.values():
        if not fee.get("used"):
            continue
        if "per_order" in fee:
            total += fee["per_order_heavy"] if heavy and "per_order_heavy" in fee else fee["per_order"]
        if "per_event" in fee:
            total += fee["per_event"] * fee["event_rate"]
    return total


def promo_plan(config: dict) -> pd.DataFrame:
    """Harga asli and promo price per promo period (store discount only)."""
    rows = []
    for sku in config["skus"]:
        row = {"sku": sku["sku"], "sku_name": sku["name"], "harga_asli": sku["price"]}
        for key, promo in config["promo_scenarios"].items():
            row[f"harga_{key}"] = int(promo_price(sku["price"], discount_for(sku, key, promo)))
        rows.append(row)
    return pd.DataFrame(rows)


def unit_economics(config: dict) -> pd.DataFrame:
    rows = []
    for platform in config["platforms"]:
        fees = config["fees"][platform]
        pct_fees = _pct_fees(fees)
        aff_rate = config["affiliate_commission"][platform]
        for sku in config["skus"]:
            fixed_fee_rp = order_fees(fees, sku["heavy"]) / sku["units_per_order"]
            hpp = sku["hpp"]
            for scenario, promo in config["promo_scenarios"].items():
                discount = discount_for(sku, scenario, promo)
                shown_price = promo_price(sku["price"], discount)
                net_price = shown_price * (1 - promo["voucher_pct"])
                pct_fee_rp = sum(_pct_fee(net_price, f) for f in pct_fees.values())
                fees_rp = pct_fee_rp + fixed_fee_rp
                contribution = net_price - hpp - fees_rp
                cm_pct = contribution / net_price
                rows.append({
                    "platform": platform,
                    "scenario": scenario,
                    "sku": sku["sku"],
                    "sku_name": sku["name"],
                    "harga_asli": sku["price"],
                    "discount_pct": discount,
                    "promo_price": int(shown_price),
                    "net_price": round(net_price),
                    "hpp": hpp,
                    "gross_margin_list": round(1 - hpp / sku["price"], 4),
                    "pct_fees": round(pct_fee_rp),
                    "fixed_fees": round(fixed_fee_rp),
                    "total_fees_pct_of_net": round(fees_rp / net_price, 4),
                    "contribution": round(contribution),
                    "cm_pct": round(cm_pct, 4),
                    "bep_roas": round(1 / cm_pct, 2) if cm_pct > 0 else float("inf"),
                    "cm_pct_affiliate_sale": round((contribution - net_price * aff_rate) / net_price, 4),
                    "share": sku[f"share_{platform}"],
                })
    return pd.DataFrame(rows)


def minimum_price(config: dict) -> pd.DataFrame:
    """Lowest list price that keeps the target contribution margin in each scenario.

    list_price = (hpp + fixed fees per unit)
                 / [(1 - discount) x (1 - voucher) x (1 - % fees - target_cm)]
    Percentage fee caps are ignored (they never bind at these prices).
    """
    rows = []
    for sku in config["skus"]:
        row = {"sku": sku["sku"], "sku_name": sku["name"], "harga_asli": sku["price"], "hpp": sku["hpp"]}
        for platform in config["platforms"]:
            fees = config["fees"][platform]
            pct = sum(f["rate"] for f in _pct_fees(fees).values())
            fixed = order_fees(fees, sku["heavy"]) / sku["units_per_order"]
            for scenario, target in config["target_cm"].items():
                promo = config["promo_scenarios"][scenario]
                k = (1 - discount_for(sku, scenario, promo)) * (1 - promo["voucher_pct"])
                row[f"min_{platform}_{scenario}"] = round((sku["hpp"] + fixed) / (k * (1 - pct - target)), -2)
        row["min_price"] = max(v for k_, v in row.items() if k_.startswith("min_"))
        rows.append(row)
    return pd.DataFrame(rows)


def platform_bep(df: pd.DataFrame) -> pd.DataFrame:
    """Sales-weighted contribution margin -> platform break-even ROAS."""
    out = (
        df.groupby(["platform", "scenario"])
        .apply(lambda g: (g["cm_pct"] * g["share"]).sum() / g["share"].sum(), include_groups=False)
        .rename("cm_pct_weighted")
        .reset_index()
    )
    out["bep_roas"] = (1 / out["cm_pct_weighted"]).round(2)
    out["cm_pct_weighted"] = out["cm_pct_weighted"].round(4)
    return out


def main() -> None:
    config = load_config()
    plan = promo_plan(config)
    df = unit_economics(config)
    plat = platform_bep(df)
    mins = minimum_price(config)
    RESULTS.mkdir(exist_ok=True)
    plan.to_csv(RESULTS / "promo_plan.csv", index=False)
    df.to_csv(RESULTS / "unit_economics_preview.csv", index=False)
    plat.to_csv(RESULTS / "bep_roas_platform_preview.csv", index=False)
    mins.to_csv(RESULTS / "minimum_price.csv", index=False)
    print(plan.to_string(index=False))
    print()
    print(df.pivot_table(index="sku", columns=["platform", "scenario"], values="cm_pct", sort=False))
    print()
    print(plat)
    print()
    print(mins[["sku", "harga_asli", "min_price"]].to_string(index=False))


if __name__ == "__main__":
    main()
