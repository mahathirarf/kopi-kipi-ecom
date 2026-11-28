"""Build docs/kopikipi_assumptions.xlsx from config/kopikipi_config.yaml.

The workbook lets readers see (and change) every fee and promo assumption.
All margins are live Excel formulas driven by the input cells (blue text).

Run from the repository root:
    python -m src.build_assumptions_workbook
"""

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.utils import ROOT, load_config

OUT = ROOT / "docs" / "kopikipi_assumptions.xlsx"

FONT = "Arial"
BLUE = Font(name=FONT, color="0000FF")
BLACK = Font(name=FONT)
GREEN = Font(name=FONT, color="008000")
BOLD = Font(name=FONT, bold=True)
HEADER = Font(name=FONT, bold=True, color="FFFFFF")
TITLE = Font(name=FONT, bold=True, size=14)
HEADER_FILL = PatternFill("solid", fgColor="4F3A2B")
KEY_FILL = PatternFill("solid", fgColor="FFFF00")
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(bottom=THIN)

RP = '#,##0;(#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
MULT = '0.00"x"'

PERIODS = [("aon", "AON"), ("payday", "Payday"), ("double_date", "Double date")]
PLATFORM_NAMES = {"shopee": "Shopee", "tiktok": "TikTok Shop"}

FEE_ROWS = [
    # platform, key, name, description, source
    ("shopee", "admin_fee", "Admin fee",
     "Shopee's main commission on every sale; F&B / FMCG is Category A.", "S1"),
    ("shopee", "order_processing_fee", "Order processing fee",
     "Flat fee per completed order, regardless of order value or items.", "S1"),
    ("shopee", "free_shipping_xtra", "Free Shipping XTRA (Gratis Ongkir XTRA)",
     "Shopee subsidises buyer shipping; charged on every completed order.", "S2"),
    ("shopee", "promo_xtra", "Promo XTRA",
     "Shopee co-funds cashback / vouchers; charged on every completed order. Rate confirmed in Seller Centre.", "Seller Centre"),
    ("shopee", "promo_xtra_plus", "Promo XTRA+",
     "Seasonal higher-subsidy version (e.g. Eid). Not joined.", "S3"),
    ("shopee", "live_xtra", "Shopee Live XTRA",
     "Subsidised vouchers during live streams. Organic live not modelled.", "S5"),
    ("shopee", "spaylater_xtra", "SPayLater XTRA 0%",
     "Seller covers 0% instalment interest (2.5-4%). Not relevant at this price.", "S4"),
    ("shopee", "pre_order_fee", "Pre-order fee",
     "Only for pre-order products; Kopi Kipi is ready stock.", "S4"),
    ("shopee", "packing_material", "Packing material",
     "Seller cost: box, bubble wrap, tape. Not a platform fee.", "Assumption"),
    ("tiktok", "platform_commission", "Platform commission",
     "TikTok's main commission; non-mall 2.5-10%, most 9-10%. Coffee rate confirmed in Seller Center.", "S7, Seller Center"),
    ("tiktok", "dynamic_commission", "Dynamic commission",
     "Charged on every shipped order; funds free shipping and cashback. Cap Rp60,000/item.", "S6"),
    ("tiktok", "order_processing_fee", "Order processing fee",
     "Flat fee per shipped order; not refunded on returns.", "S8"),
    ("tiktok", "logistics_service_fee", "Logistics service fee",
     "Since 1 May 2026; share of buyer shipping, capped ~Rp5,055/order. Java-Java average assumed.", "S9"),
    ("tiktok", "failed_delivery_return_fee", "Failed delivery / return fee",
     "Penalty up to Rp5,000 per failed delivery or buyer-caused return; 1% of orders assumed.", "S10"),
    ("tiktok", "mall_payment_fee", "TikTok Mall payment fee",
     "Mall stores only (1.8%, max Rp50,000). Kopi Kipi is non-mall.", "S5"),
    ("tiktok", "growth_xtra", "Growth Xtra",
     "Optional promotion programme (2-4%) with admin discount; net cost unclear.", "S5"),
    ("tiktok", "gmv_max_commission_discount", "GMV Max commission discount",
     "Store-wide discount if GMV Max spend >= 3% of GMV; size unknown.", "S7"),
    ("tiktok", "packing_material", "Packing material",
     "Seller cost: box, bubble wrap, tape. Not a platform fee.", "Assumption"),
]

SOURCES = [
    ("S1", "kiakrikil.com - Biaya Admin Shopee 2026", "https://kiakrikil.com/?p=1800"),
    ("S2", "Bisnis.com - Mulai 2 Mei, Ini Aturan Baru Gratis Ongkir Shopee",
     "https://teknologi.bisnis.com/read/20260502/84/1970767/mulai-2-mei-ini-aturan-baru-gratis-ongkir-shopee"),
    ("S3", "BigSeller - Promo XTRA+ Shopee Idul Fitri 2026",
     "https://www.bigseller.com/blog/articleDetails/4391/promo-xtra-plus-shopee-idul-fitri.htm"),
    ("S4", "Metro TV News - Shopee Kerek Biaya Admin Mulai 2026",
     "https://www.metrotvnews.com/read/NxGCP3en-shopee-kerek-biaya-admin-mulai-2026-segini-nominalnya"),
    ("S5", "Bisnis.com - Biaya Wajib Seller, TikTok Shop vs Shopee",
     "https://teknologi.bisnis.com/read/20260521/266/1975364/biaya-wajib-seller-tiktok-shop-vs-shopee-siapa-paling-banyak"),
    ("S6", "Metro TV News - Komisi TikTok Shop Dipangkas, Maksimal Rp60 Ribu/Item",
     "https://www.metrotvnews.com/read/k8oCQyP4-komisi-tiktok-shop-dipangkas-maksimal-rp60-ribu-item"),
    ("S7", "Katadata - TikTok Shop Tokopedia Sesuaikan Biaya Admin Seller per 18 Mei",
     "https://katadata.co.id/amp/digital/e-commerce/6a0a8ae3741b3/tiktok-shop-tokopedia-sesuaikan-biaya-admin-seller-per-18-mei-ada-yang-naik"),
    ("S8", "Bisnis.com - Tokopedia-TikTok Mulai Berlakukan Biaya Seller Rp1.250",
     "https://teknologi.bisnis.com/read/20250811/266/1901232/tokopedia-tiktok-mulai-berlakukan-biaya-seller-rp1250-per-transaksi-hari-ini"),
    ("S9", "Bisnis.com - TikTok Shop Terapkan Biaya Layanan Logistik Baru",
     "https://teknologi.bisnis.com/read/20260411/84/1965860/tiktok-shop-terapkan-biaya-layanan-logistik-baru-bagi-penjual-per-1-mei-2026"),
    ("S10", "Bisnis.com - TikTok Shop Bebankan Biaya Pengiriman Gagal dan Retur",
     "https://teknologi.bisnis.com/read/20260531/266/1977373/tiktok-shop-bebankan-biaya-pengiriman-gagal-dan-retur-ke-seller"),
]


def _type_label(t: str) -> str:
    return {
        "mandatory": "Mandatory",
        "optional": "Optional",
        "mandatory_mall_only": "Mandatory (mall only)",
        "optional_discount": "Optional (discount)",
        "seller_cost": "Seller cost",
    }.get(t, t)


def _header(ws, row: int, labels: list[str], widths: list[int] | None = None) -> None:
    for i, label in enumerate(labels, start=1):
        c = ws.cell(row=row, column=i, value=label)
        c.font, c.fill = HEADER, HEADER_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    if widths:
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def _set(ws, ref: str, value, font=BLACK, fmt=None):
    c = ws[ref]
    c.value, c.font = value, font
    if fmt:
        c.number_format = fmt
    return c


def build(config: dict) -> Workbook:
    wb = Workbook()

    # ---------------------------------------------------------------- About
    ws = wb.active
    ws.title = "About"
    ws.column_dimensions["A"].width = 110
    lines = [
        ("Kopi Kipi - Fee & Promo Assumptions", TITLE),
        ("Kopi Kipi is a fictional coffee brand. Platform fees follow the real Shopee and TikTok Shop "
         "(Indonesia) structures as of November 2026, for a non-mall food & beverage store.", BLACK),
        ("", BLACK),
        ("How to read this workbook", BOLD),
        ("Blue text = input you can change. Black text = formula. Green text = link to another sheet.", BLACK),
        ("Change any blue cell (a fee rate, a price, a discount) and every margin and break-even ROAS updates.", BLACK),
        ("", BLACK),
        ("Sheets", BOLD),
        ("Fees - every platform fee and seller cost, mandatory or optional, used or not, with source.", BLACK),
        ("Promo Periods - store discount and seller voucher for AON, payday and double date.", BLACK),
        ("SKUs - list price (harga asli), HPP, order size, sales share and discount per period.", BLACK),
        ("Promo Plan - price shown and price paid by the buyer in each promo period.", BLACK),
        ("Unit Economics - contribution margin and break-even ROAS per SKU, platform and period.", BLACK),
        ("Platform BEP - sales-weighted break-even ROAS per platform and the no-loss check.", BLACK),
        ("Sources - articles used for the fee figures (accessed 28 Nov 2026).", BLACK),
        ("", BLACK),
        ("Key definitions", BOLD),
        ("Promo price = harga asli x (1 - store discount), rounded to Rp100.", BLACK),
        ("Net price (paid by buyer, = GMV base) = promo price x (1 - seller voucher).", BLACK),
        ("Contribution = net price x (1 - % fees) - fixed costs per unit - HPP. CM% = contribution / net price.", BLACK),
        ("Break-even ROAS = 1 / CM%: the GMV each Rp1 of ad spend must bring for the ad to break even.", BLACK),
        ("Ad-driven sales pay no affiliate commission; 'CM% via affiliate' shows the margin when a creator sells it.", BLACK),
        ("", BLACK),
        ("Simplifications", BOLD),
        ("The November 2026 fee structure is applied to the whole data period (Nov 2024 - Nov 2026).", BLACK),
        ("Orders are treated as single-SKU; fixed per-order costs are spread over units_per_order.", BLACK),
        ("Per-item fee caps are listed but never bind at these prices, so % fees are applied without caps.", BLACK),
        ("RTD bottles are shelf-stable (UHT + aseptic) from a contract manufacturer; HPP values are estimates.", BLACK),
        ("Shopee Promo XTRA (4.5%) and TikTok platform commission for coffee (9.5%) were confirmed in Seller Centre / Seller Center by the author.", BLACK),
    ]
    for i, (text, font) in enumerate(lines, start=1):
        c = ws.cell(row=i, column=1, value=text)
        c.font = font
        c.alignment = Alignment(wrap_text=True)

    # ---------------------------------------------------------------- Fees
    ws = wb.create_sheet("Fees")
    _header(ws, 1, ["Platform", "Fee", "Type", "Rate (% of net price)", "Cap per item (Rp)",
                    "Per order (Rp)", "Per order, 6-pack (Rp)", "Per event (Rp)", "Event rate",
                    "Used", "Description", "Source"],
            [12, 34, 20, 12, 12, 12, 14, 11, 10, 8, 70, 10])
    fees_cfg = config["fees"]
    r = 2
    for platform, key, name, desc, src in FEE_ROWS:
        f = fees_cfg[platform][key]
        ws.cell(row=r, column=1, value=PLATFORM_NAMES[platform]).font = BLACK
        ws.cell(row=r, column=2, value=name).font = BLACK
        ws.cell(row=r, column=3, value=_type_label(f["type"])).font = BLACK
        rate = f.get("rate")
        if rate is None and "rate_range" in f:
            c = ws.cell(row=r, column=4, value=f"{f['rate_range'][0]:.0%}-{f['rate_range'][1]:.0%}")
            c.font = BLACK
        else:
            _set(ws, f"D{r}", rate, BLUE if rate is not None else BLACK, PCT)
        _set(ws, f"E{r}", f.get("cap_item"), BLUE, RP)
        if "per_event" in f:
            _set(ws, f"H{r}", f["per_event"], BLUE, RP)
            _set(ws, f"I{r}", f["event_rate"], BLUE, PCT)
            _set(ws, f"F{r}", f"=H{r}*I{r}", BLACK, RP)
        else:
            _set(ws, f"F{r}", f.get("per_order"), BLUE, RP)
        if "per_order_heavy" in f:
            _set(ws, f"G{r}", f["per_order_heavy"], BLUE, RP)
        elif "per_order" in f or "per_event" in f:
            _set(ws, f"G{r}", f"=F{r}", BLACK, RP)
        _set(ws, f"J{r}", "Yes" if f.get("used") else "No", BLUE)
        ws.cell(row=r, column=11, value=desc).font = BLACK
        ws.cell(row=r, column=12, value=src).font = BLACK
        if f.get("source") == "seller_centre":
            ws[f"D{r}"].comment = Comment("Confirmed in Shopee Seller Centre / TikTok Shop Seller Center by the author.",
                                          "Kopi Kipi")
        r += 1
    last_fee = r - 1
    # affiliate commission rows
    aff_rows = {}
    for platform in config["platforms"]:
        ws.cell(row=r, column=1, value=PLATFORM_NAMES[platform]).font = BLACK
        ws.cell(row=r, column=2, value="Affiliate commission").font = BLACK
        ws.cell(row=r, column=3, value="Optional").font = BLACK
        _set(ws, f"D{r}", config["affiliate_commission"][platform], BLUE, PCT)
        _set(ws, f"J{r}", "Affiliate sales only", BLUE)
        ws.cell(row=r, column=11, value="Paid to creators only on sales through their links or content; "
                                        "rate set by the seller (Kopi Kipi assumption).").font = BLACK
        ws.cell(row=r, column=12, value="Assumption").font = BLACK
        aff_rows[platform] = r
        r += 1

    # summary block
    r += 1
    ws.cell(row=r, column=1, value="Summary of costs used (formulas)").font = BOLD
    r += 1
    for i, label in enumerate(["Platform", "% fees", "Fixed per order (Rp)", "Fixed per order, 6-pack (Rp)",
                               "Affiliate commission"], start=1):
        c = ws.cell(row=r, column=i, value=label)
        c.font, c.fill = HEADER, HEADER_FILL
    r += 1
    summary_row = {}
    rng = lambda col: f"${col}$2:${col}${last_fee}"
    for platform in config["platforms"]:
        name = PLATFORM_NAMES[platform]
        ws.cell(row=r, column=1, value=name).font = BLACK
        _set(ws, f"B{r}", f'=SUMIFS({rng("D")},{rng("A")},$A{r},{rng("J")},"Yes")', BLACK, PCT)
        _set(ws, f"C{r}", f'=SUMIFS({rng("F")},{rng("A")},$A{r},{rng("J")},"Yes")', BLACK, RP)
        _set(ws, f"D{r}", f'=SUMIFS({rng("G")},{rng("A")},$A{r},{rng("J")},"Yes")', BLACK, RP)
        _set(ws, f"E{r}", f"=D{aff_rows[platform]}", BLACK, PCT)
        summary_row[platform] = r
        r += 1
    fee_summary = {"first": min(summary_row.values()), "last": max(summary_row.values())}

    # ---------------------------------------------------------------- Promo Periods
    ws = wb.create_sheet("Promo Periods")
    _header(ws, 1, ["Period", "When", "Store discount", "Seller voucher", "Target CM (min)"],
            [14, 36, 14, 14, 16])
    when = {"aon": "Normal days", "payday": "25th to 2nd of the month",
            "double_date": "Twin dates (11.11, 12.12, ...)"}
    for i, (key, label) in enumerate(PERIODS, start=2):
        promo = config["promo_scenarios"][key]
        ws.cell(row=i, column=1, value=label).font = BLACK
        ws.cell(row=i, column=2, value=when[key]).font = BLACK
        _set(ws, f"C{i}", promo["discount_pct"], BLUE, PCT)
        _set(ws, f"D{i}", promo["voucher_pct"], BLUE, PCT)
        if key in config["target_cm"]:
            _set(ws, f"E{i}", config["target_cm"][key], BLUE, PCT)
    ws["A6"] = "Store discount is shown as a crossed-out price; the seller voucher applies on top."
    ws["A7"] = ("Rule: no SKU is sold at a loss in any period, even via an affiliate (max commission 12%), "
                "so double-date CM must stay >= 14%.")
    for ref in ("A6", "A7"):
        ws[ref].font = BLACK
    ws["A9"] = "SKU-specific discounts (e.g. specialty beans) are set on the SKUs sheet."
    ws["A9"].font = BLACK

    # ---------------------------------------------------------------- SKUs
    ws = wb.create_sheet("SKUs")
    _header(ws, 1, ["SKU", "SKU name", "Category", "Size", "Harga asli (Rp)", "HPP (Rp)", "Gross margin",
                    "Units per order", "6-pack (heavy)", "Share of Shopee GMV", "Share of TikTok GMV",
                    "AON", "Payday", "Double date", "Launch"],
            [12, 30, 12, 12, 14, 12, 12, 11, 10, 12, 12, 9, 9, 11, 12])
    ws["L1"].comment = Comment("Store discount per period. Black = period default from 'Promo Periods'; "
                               "blue = SKU-specific override.", "Kopi Kipi")
    skus = config["skus"]
    for i, s in enumerate(skus, start=2):
        ws.cell(row=i, column=1, value=s["sku"]).font = BLACK
        ws.cell(row=i, column=2, value=s["name"]).font = BLACK
        ws.cell(row=i, column=3, value=s["category"]).font = BLACK
        ws.cell(row=i, column=4, value=s["size"]).font = BLACK
        _set(ws, f"E{i}", s["price"], BLUE, RP)
        _set(ws, f"F{i}", s["hpp"], BLUE, RP)
        _set(ws, f"G{i}", f"=1-F{i}/E{i}", BLACK, PCT)
        _set(ws, f"H{i}", s["units_per_order"], BLUE, "0.0")
        _set(ws, f"I{i}", "Yes" if s["heavy"] else "No", BLUE)
        _set(ws, f"J{i}", s["share_shopee"], BLUE, PCT)
        _set(ws, f"K{i}", s["share_tiktok"], BLUE, PCT)
        for j, (key, _) in enumerate(PERIODS):
            col = get_column_letter(12 + j)
            override = s.get("promo_discount", {}).get(key)
            if override is not None:
                _set(ws, f"{col}{i}", override, BLUE, PCT)
            else:
                _set(ws, f"{col}{i}", f"='Promo Periods'!$C${2 + j}", GREEN, PCT)
        ws.cell(row=i, column=15, value=s["launch"]).font = BLACK
    last_sku = len(skus) + 1
    tr = last_sku + 1
    ws.cell(row=tr, column=1, value="Total").font = BOLD
    _set(ws, f"J{tr}", f"=SUM(J2:J{last_sku})", BOLD, PCT)
    _set(ws, f"K{tr}", f"=SUM(K2:K{last_sku})", BOLD, PCT)
    ws.cell(row=tr + 2, column=1, value=(
        "HPP = contract-manufacturer price per unit incl. packaging and inbound freight (estimate). "
        "Shares are steady-state shares of platform GMV after launch.")).font = BLACK

    sku_rng = lambda col: f"SKUs!${col}$2:${col}${last_sku}"

    # ---------------------------------------------------------------- Promo Plan
    ws = wb.create_sheet("Promo Plan")
    _header(ws, 1, ["SKU", "SKU name", "Harga asli (Rp)",
                    "AON price (Rp)", "Payday price (Rp)", "Double date price (Rp)",
                    "AON paid by buyer (Rp)", "Payday paid by buyer (Rp)", "Double date paid by buyer (Rp)"],
            [12, 30, 14, 14, 14, 16, 16, 16, 18])
    for i in range(2, last_sku + 1):
        _set(ws, f"A{i}", f"=SKUs!A{i}", GREEN)
        _set(ws, f"B{i}", f"=SKUs!B{i}", GREEN)
        _set(ws, f"C{i}", f"=SKUs!E{i}", GREEN, RP)
        for j in range(3):
            price_col = get_column_letter(4 + j)
            paid_col = get_column_letter(7 + j)
            disc_col = get_column_letter(12 + j)
            _set(ws, f"{price_col}{i}", f"=ROUND(C{i}*(1-SKUs!{disc_col}{i}),-2)", BLACK, RP)
            _set(ws, f"{paid_col}{i}", f"={price_col}{i}*(1-'Promo Periods'!$D${2 + j})", BLACK, RP)
    ws.cell(row=last_sku + 2, column=1, value=(
        "Price = harga asli after store discount (rounded to Rp100). Paid by buyer = price after seller "
        "voucher; this is the GMV base used for ROAS.")).font = BLACK

    # ---------------------------------------------------------------- Unit Economics
    ws = wb.create_sheet("Unit Economics")
    cols = ["Platform", "Period", "SKU", "SKU name", "Harga asli (Rp)", "Store discount", "Promo price (Rp)",
            "Seller voucher", "Net price (Rp)", "% fees", "Fixed per order (Rp)", "Units per order",
            "Fixed per unit (Rp)", "HPP (Rp)", "Contribution (Rp)", "CM%", "Break-even ROAS",
            "Affiliate commission", "CM% via affiliate", "Share of platform GMV"]
    _header(ws, 1, cols, [12, 12, 12, 30, 13, 10, 13, 10, 13, 9, 12, 10, 12, 11, 13, 9, 11, 11, 11, 11])
    r = 2
    for platform in config["platforms"]:
        srow = summary_row[platform]
        share_col = "J" if platform == "shopee" else "K"
        for j, (key, label) in enumerate(PERIODS):
            disc_col = get_column_letter(12 + j)
            for i in range(2, last_sku + 1):
                ws.cell(row=r, column=1, value=PLATFORM_NAMES[platform]).font = BLACK
                ws.cell(row=r, column=2, value=label).font = BLACK
                _set(ws, f"C{r}", f"=SKUs!A{i}", GREEN)
                _set(ws, f"D{r}", f"=SKUs!B{i}", GREEN)
                _set(ws, f"E{r}", f"=SKUs!E{i}", GREEN, RP)
                _set(ws, f"F{r}", f"=SKUs!{disc_col}{i}", GREEN, PCT)
                _set(ws, f"G{r}", f"=ROUND(E{r}*(1-F{r}),-2)", BLACK, RP)
                _set(ws, f"H{r}", f"='Promo Periods'!$D${2 + j}", GREEN, PCT)
                _set(ws, f"I{r}", f"=G{r}*(1-H{r})", BLACK, RP)
                _set(ws, f"J{r}", f"=Fees!$B${srow}", GREEN, PCT)
                _set(ws, f"K{r}", f'=IF(SKUs!I{i}="Yes",Fees!$D${srow},Fees!$C${srow})', GREEN, RP)
                _set(ws, f"L{r}", f"=SKUs!H{i}", GREEN, "0.0")
                _set(ws, f"M{r}", f"=K{r}/L{r}", BLACK, RP)
                _set(ws, f"N{r}", f"=SKUs!F{i}", GREEN, RP)
                _set(ws, f"O{r}", f"=I{r}*(1-J{r})-M{r}-N{r}", BLACK, RP)
                _set(ws, f"P{r}", f"=IF(I{r}>0,O{r}/I{r},0)", BLACK, PCT)
                _set(ws, f"Q{r}", f'=IF(P{r}>0,1/P{r},"Loss")', BLACK, MULT)
                _set(ws, f"R{r}", f"=Fees!$E${srow}", GREEN, PCT)
                _set(ws, f"S{r}", f"=P{r}-R{r}", BLACK, PCT)
                _set(ws, f"T{r}", f"=SKUs!{share_col}{i}", GREEN, PCT)
                r += 1
    last_ue = r - 1
    ue = lambda col: f"'Unit Economics'!${col}$2:${col}${last_ue}"

    # ---------------------------------------------------------------- Platform BEP
    ws = wb.create_sheet("Platform BEP")
    _header(ws, 1, ["Platform", "Period", "Weighted CM%", "Break-even ROAS",
                    "Lowest CM%", "Lowest CM% via affiliate", "Any SKU at a loss?"],
            [14, 14, 14, 15, 12, 16, 16])
    r = 2
    for platform in config["platforms"]:
        for key, label in PERIODS:
            name = PLATFORM_NAMES[platform]
            ws.cell(row=r, column=1, value=name).font = BLACK
            ws.cell(row=r, column=2, value=label).font = BLACK
            cond = f'({ue("A")}=$A{r})*({ue("B")}=$B{r})'
            _set(ws, f"C{r}", f"=SUMPRODUCT({cond}*{ue('P')}*{ue('T')})/SUMPRODUCT({cond}*{ue('T')})",
                 BLACK, PCT)
            _set(ws, f"D{r}", f"=1/C{r}", BOLD, MULT)
            _set(ws, f"E{r}", f'=_xlfn.MINIFS({ue("P")},{ue("A")},$A{r},{ue("B")},$B{r})', BLACK, PCT)
            _set(ws, f"F{r}", f'=_xlfn.MINIFS({ue("S")},{ue("A")},$A{r},{ue("B")},$B{r})', BLACK, PCT)
            _set(ws, f"G{r}", f'=IF(F{r}>0,"No","Yes")', BOLD)
            r += 1
    ws.cell(row=r + 1, column=1, value=(
        "Weighted CM% uses each SKU's share of platform GMV. Break-even ROAS is the platform-level minimum "
        "ROAS for ads to break even in that period.")).font = BLACK

    # ---------------------------------------------------------------- Sources
    ws = wb.create_sheet("Sources")
    _header(ws, 1, ["ID", "Source", "URL"], [6, 70, 110])
    for i, (sid, title, url) in enumerate(SOURCES, start=2):
        ws.cell(row=i, column=1, value=sid).font = BLACK
        ws.cell(row=i, column=2, value=title).font = BLACK
        c = ws.cell(row=i, column=3, value=url)
        c.hyperlink, c.font = url, Font(name=FONT, color="0563C1", underline="single")
    ws.cell(row=len(SOURCES) + 3, column=1, value=(
        "Accessed 28 November 2026. Fees change often: check Shopee Seller Centre and TikTok Shop Seller "
        "Center before reusing these numbers.")).font = BLACK

    for sheet in wb.worksheets:
        for row in sheet.iter_rows():
            for c in row:
                if c.font is None or c.font.name != FONT:
                    c.font = Font(name=FONT, bold=c.font.bold if c.font else False)
    return wb


def write_csv_tables(config: dict) -> None:
    """Plain CSV copies that GitHub renders as tables (values, not formulas)."""
    import pandas as pd

    from src.unit_economics import platform_bep, promo_plan, unit_economics

    out = ROOT / "docs" / "tables"
    out.mkdir(parents=True, exist_ok=True)

    rows = []
    for platform, key, name, desc, src in FEE_ROWS:
        f = config["fees"][platform][key]
        per_order = f.get("per_order", f.get("per_event", 0) * f.get("event_rate", 0) or None)
        rows.append({
            "platform": PLATFORM_NAMES[platform], "fee": name, "type": _type_label(f["type"]),
            "rate": f.get("rate", "-".join(f"{x:.0%}" for x in f.get("rate_range", [])) or None),
            "cap_per_item_rp": f.get("cap_item"),
            "per_order_rp": per_order,
            "per_order_6pack_rp": f.get("per_order_heavy", per_order),
            "used": "Yes" if f.get("used") else "No", "description": desc, "source": src,
        })
    for platform in config["platforms"]:
        rows.append({"platform": PLATFORM_NAMES[platform], "fee": "Affiliate commission", "type": "Optional",
                     "rate": config["affiliate_commission"][platform], "used": "Affiliate sales only",
                     "description": "Paid to creators only on sales through their links or content.",
                     "source": "Assumption"})
    fees = pd.DataFrame(rows)
    for col in ("cap_per_item_rp", "per_order_rp", "per_order_6pack_rp"):
        fees[col] = fees[col].astype("Int64")
    fees.to_csv(out / "fees.csv", index=False)

    pd.DataFrame([{"period": label, "store_discount": config["promo_scenarios"][k]["discount_pct"],
                   "seller_voucher": config["promo_scenarios"][k]["voucher_pct"],
                   "target_cm_min": config["target_cm"].get(k)} for k, label in PERIODS]
                 ).to_csv(out / "promo_periods.csv", index=False)

    ue = unit_economics(config)
    plan = promo_plan(config)
    paid = ue[ue.platform == "shopee"].pivot_table(index="sku", columns="scenario", values="net_price", sort=False)
    for key, _ in PERIODS:
        plan[f"paid_by_buyer_{key}"] = plan["sku"].map(paid[key]).round().astype(int)
    plan.to_csv(out / "promo_plan.csv", index=False)

    cols = ["platform", "scenario", "sku", "sku_name", "harga_asli", "discount_pct", "promo_price", "net_price",
            "hpp", "total_fees_pct_of_net", "contribution", "cm_pct", "bep_roas", "cm_pct_affiliate_sale"]
    ue[cols].to_csv(out / "unit_economics.csv", index=False)
    platform_bep(ue).to_csv(out / "platform_bep.csv", index=False)
    print(f"Saved CSV tables to {out}")


def main() -> None:
    config = load_config()
    wb = build(config)
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"Saved {OUT} (run LibreOffice/Excel recalculation to cache formula values)")
    write_csv_tables(config)


if __name__ == "__main__":
    main()
