"""Unit economics and break-even ROAS per SKU per platform.

Definitions (per unit, in Rp):
    list_price      = SKU price before seller-funded promo
    net_price       = list_price x (1 - discount_pct - voucher_pct)
                      -> what the buyer pays; the same base as platform GMV/ROAS
    platform_fees   = percentage fees on net_price (with per-item caps)
                      + fixed per-order fees / units_per_order
    contribution    = net_price - hpp - platform_fees [- affiliate commission]
    cm_pct          = contribution / net_price
    bep_roas        = 1 / cm_pct   (GMV per Rp 1 of ad spend needed to break even)

Ad-driven sales do not pay affiliate commission, so break-even ROAS for ads uses
the direct contribution. The affiliate contribution is reported separately.

Run from the repository root:
    python -m src.unit_economics
"""

import pandas as pd

from src.utils import RESULTS, load_config


def _pct_fee(net_price: float, fee: dict) -> float:
    amount = net_price * fee["rate"]
    cap = fee.get("cap_item")
    return min(amount, cap) if cap else amount


def _order_fees(platform_fees: dict, heavy: bool) -> float:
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


def unit_economics(config: dict) -> pd.DataFrame:
    rows = []
    for platform in config["platforms"]:
        fees = config["fees"][platform]
        pct_fees = {k: f for k, f in fees.items() if f.get("used") and "rate" in f}
        aff_rate = config["affiliate_commission"][platform]
        order_fees = None
        for sku in config["skus"]:
            order_fees = _order_fees(fees, sku["heavy"])
            hpp = sku["price"] * (1 - sku["gross_margin"])
            for scenario, promo in config["promo_scenarios"].items():
                net_price = sku["price"] * (1 - promo["discount_pct"] - promo["voucher_pct"])
                pct_fee_rp = sum(_pct_fee(net_price, f) for f in pct_fees.values())
                fixed_fee_rp = order_fees / sku["units_per_order"]
                fees_rp = pct_fee_rp + fixed_fee_rp
                contribution = net_price - hpp - fees_rp
                contribution_aff = contribution - net_price * aff_rate
                cm_pct = contribution / net_price
                rows.append({
                    "platform": platform,
                    "scenario": scenario,
                    "sku": sku["sku"],
                    "name": sku["name"],
                    "list_price": sku["price"],
                    "net_price": round(net_price),
                    "hpp": round(hpp),
                    "pct_fees": round(pct_fee_rp),
                    "fixed_fees": round(fixed_fee_rp),
                    "total_fees_pct_of_net": round(fees_rp / net_price, 4),
                    "contribution": round(contribution),
                    "cm_pct": round(cm_pct, 4),
                    "bep_roas": round(1 / cm_pct, 2) if cm_pct > 0 else float("inf"),
                    "cm_pct_affiliate_sale": round(contribution_aff / net_price, 4),
                    "share": sku[f"share_{platform}"],
                })
    return pd.DataFrame(rows)


def platform_bep(df: pd.DataFrame) -> pd.DataFrame:
    """Sales-weighted contribution margin -> platform break-even ROAS."""
    out = (
        df.assign(w=df["share"])
        .groupby(["platform", "scenario"])
        .apply(lambda g: (g["cm_pct"] * g["w"]).sum() / g["w"].sum(), include_groups=False)
        .rename("cm_pct_weighted")
        .reset_index()
    )
    out["bep_roas"] = (1 / out["cm_pct_weighted"]).round(2)
    out["cm_pct_weighted"] = out["cm_pct_weighted"].round(4)
    return out


def main() -> None:
    config = load_config()
    df = unit_economics(config)
    plat = platform_bep(df)
    RESULTS.mkdir(exist_ok=True)
    df.to_csv(RESULTS / "unit_economics_preview.csv", index=False)
    plat.to_csv(RESULTS / "bep_roas_platform_preview.csv", index=False)
    print(df.pivot_table(index=["sku", "name"], columns=["platform", "scenario"], values="bep_roas"))
    print()
    print(plat)


if __name__ == "__main__":
    main()
