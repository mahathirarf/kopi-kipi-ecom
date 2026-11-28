# Platform Fee Assumptions

Kopi Kipi is a fictional brand, but its marketplace fees follow the **real fee structures of Shopee and TikTok Shop by Tokopedia in Indonesia as of November 2026**. The store is assumed to be a **non-mall seller in the food & beverage category**. Machine-readable values live in [`config/kopikipi_config.yaml`](../config/kopikipi_config.yaml).

## Simplifications

- **One fee structure for the whole data period.** Both platforms changed their fees several times in 2026 (Shopee in January and May, TikTok Shop in February, May and September). The November 2026 structure is applied to every day from Nov 2024 to Nov 2026.
- **Single-SKU orders.** Fixed per-order fees are spread over the average number of units of one SKU per order (`units_per_order`).
- **No small-business (UMKM) fee discount.** Some local small sellers now qualify for a 50% admin fee discount; Kopi Kipi is assumed not to.
- Two rates could not be confirmed from official sources and are marked `verified: false` in the config: Shopee Promo XTRA (4.5%) and the TikTok Shop platform commission for the coffee sub-category (9.5%).

## Shopee

| Fee | Type | Rate / amount | Used | What it is |
|---|---|---|---|---|
| Admin fee | Mandatory | 10% of net price | Yes | Shopee's main commission on every sale. Rate depends on product category; FMCG and food fall into Category A (10%). |
| Order processing fee | Mandatory | Rp1,250 per order | Yes | Flat fee per completed order, regardless of order value or number of items. |
| Free Shipping XTRA (Gratis Ongkir XTRA) | Optional | 8% of net price, max Rp40,000 per item | Yes | Shopee subsidises the buyer's shipping and the product gets a free-shipping label. Charged on every completed order, not only orders that use the shipping voucher. |
| Promo XTRA | Optional | ~4.5% of net price (unverified) | Yes | Shopee co-funds cashback/vouchers for buyers and the product gets a promo label. Charged on every completed order. |
| Promo XTRA+ | Optional (seasonal) | 6.5%, max Rp80,000 | No | Higher-subsidy version for big events (e.g. Eid). Noted in Part 1 as an extra BEP increase during those events. |
| Shopee Live XTRA | Optional | 3%, max Rp20,000 | No | Subsidised vouchers for purchases during live streams. Organic live is not modelled. |
| SPayLater XTRA 0% | Optional | 2.5–4% | No | Seller covers interest so buyers can pay in 0% instalments. Not relevant at these price points. |
| Pre-order fee | Optional | 3% | No | Only for pre-order products. Kopi Kipi is always ready stock. |
| Affiliate commission (AMS) | Optional | 10% (set by seller) | Yes, affiliate sales only | Paid to creators only on sales that come through their links or content. |

## TikTok Shop by Tokopedia

| Fee | Type | Rate / amount | Used | What it is |
|---|---|---|---|---|
| Platform commission | Mandatory | 9.5% of net price (unverified) | Yes | TikTok's main commission. Non-mall range is 2.5–10%, most categories 9–10%. |
| Dynamic commission | Mandatory | 6.5% (food & beverage), max Rp60,000 per item | Yes | Charged on every shipped order. Funds basic promotion benefits such as free shipping and cashback bonuses, so it plays the role of Shopee's optional XTRA programmes but cannot be switched off. |
| Order processing fee | Mandatory | Rp1,250 per order | Yes | Flat fee per shipped order; not refunded if the order is later returned. |
| Logistics service fee | Mandatory | Rp2,000 per order (Rp3,000 for heavy orders), assumed | Yes | Introduced 1 May 2026. Charged to the seller as a share of the buyer's shipping cost, capped at about Rp5,055 per order; Java-to-Java standard shipping is roughly Rp260–3,000. Not shown to buyers. Shopee's equivalent seller-side shipping cost is the optional Free Shipping XTRA. |
| Failed delivery / return fee | Mandatory | Rp5,000 per event × 1% of orders = Rp50 per order | Yes | Penalty when delivery fails or a buyer-caused return happens. Fully active from September 2026. |
| TikTok Mall payment fee | Mandatory (mall only) | 1.8%, max Rp50,000 | No | Applies to mall stores only. |
| Growth Xtra | Optional | 2–4% | No | Extra promotion programme; participants also get an admin-fee discount. Net cost unclear. |
| GMV Max commission discount | Optional (discount) | Unknown | No | Store-wide commission discount if GMV Max spend is at least 3% of GMV over the last 30 days. Kopi Kipi likely qualifies; ignoring it makes TikTok BEP slightly conservative. |
| Affiliate commission | Optional | 12% (set by seller) | Yes, affiliate sales only | Paid to creators on sales from their videos or live streams. |

## Summary of fees used

| | Shopee | TikTok Shop |
|---|---|---|
| Percentage fees, mandatory | 10% | 16% |
| Percentage fees, optional programmes joined | 12.5% | – |
| **Total percentage fees** | **22.5%** | **16%** |
| Fixed fees per order | Rp1,250 | ≈Rp3,300 |
| Affiliate commission (affiliate sales only) | 10% | 12% |

Shopee charges more as a percentage; TikTok charges more per order. Cheap single bottles are therefore relatively more expensive to sell on TikTok, while high-priced items such as the 6-packs are cheaper to sell there.

## How fees enter break-even ROAS

For each SKU, platform and promo scenario (per unit, in Rp):

```
promo_price   = list_price × (1 − store discount), rounded to Rp100   # price in the promo plan
net_price     = promo_price × (1 − seller voucher)                    # what the buyer pays = GMV base
fees          = net_price × percentage fees + fixed per-order fees / units_per_order
contribution  = net_price − HPP − fees
CM%           = contribution / net_price
BEP ROAS      = 1 / CM%
```

Platform-attributed ROAS is GMV ÷ ad spend, and GMV is what the buyer pays, so the margin is measured against the same base. Ad-driven sales do not pay affiliate commission, so BEP ROAS for ads uses the direct contribution; the margin on affiliate sales is reported separately.

Promo periods (seller-funded): store discount shown as a crossed-out price, plus a seller voucher on top.

| Period | Store discount | Seller voucher |
|---|---|---|
| AON (always-on) | 8% | 2.5% |
| Payday (25th–2nd) | 15% | 5% |
| Double date (e.g. 11.11, 12.12) | 20% | 7.5% |

## Product and cost assumptions

- RTD bottles are **shelf-stable** (UHT + aseptic filling) and made by a **contract manufacturer**, so they ship nationwide by regular courier with no cold chain. HPP is the contract price per unit including packaging and inbound freight. These are estimates, not supplier quotes.
- List prices were set **top-down**: high enough that, after discount, voucher, platform fees and HPP, the contribution margin stays at about **30% on AON days** and at least **15% on double-date days**. Minimum prices per SKU are in [`results/minimum_price.csv`](../results/minimum_price.csv).
- Two deliberate exceptions: **Arabika Gayo beans** (market price caps it near Rp89,000, so its margin is thin and it loses money at double-date depth) and the **6-packs** (priced about 6% below six single bottles, so margin sits slightly below target).

## Promo plan

| SKU | SKU name | Harga asli | AON (−8%) | Payday (−15%) | Double date (−20%) |
|---|---|---|---|---|---|
| KK-01-01 | Kopi Susu Gula Aren | 17.500 | 16.100 | 14.900 | 14.000 |
| KK-01-02 | Kopi Susu Original | 16.500 | 15.200 | 14.000 | 13.200 |
| KK-01-03 | Black Coffee (Americano) | 14.000 | 12.900 | 11.900 | 11.200 |
| KK-01-04 | Cold Brew Original | 23.000 | 21.200 | 19.600 | 18.400 |
| KK-01-05 | Kopi Susu Pandan | 18.500 | 17.000 | 15.700 | 14.800 |
| KK-01-06 | Caramel Latte | 19.000 | 17.500 | 16.200 | 15.200 |
| KK-01-07 | Oat Milk Latte | 27.500 | 25.300 | 23.400 | 22.000 |
| KK-02-01 | Arabika Gayo Beans | 89.000 | 81.900 | 75.600 | 71.200 |
| KK-03-01 | Kopi Susu Gula Aren Sachet | 35.000 | 32.200 | 29.800 | 28.000 |
| KK-01-01x6 | Kopi Susu Gula Aren 6-Pack | 99.000 | 91.100 | 84.200 | 79.200 |
| KK-01-02x6 | Kopi Susu Original 6-Pack | 93.000 | 85.600 | 79.000 | 74.400 |

## Preview: break-even ROAS (Phase 1a)

Platform level (sales-weighted average across SKUs):

| Platform | AON | Payday | Double date |
|---|---|---|---|
| Shopee | 3.49x | 4.30x | 5.47x |
| TikTok Shop | 3.17x | 3.88x | 4.90x |

Per SKU ("—" = loss-making at that promo depth, before any ad spend):

| SKU | SKU name | Shopee AON | Shopee payday | Shopee double date | TikTok AON | TikTok payday | TikTok double date |
|---|---|---|---|---|---|---|---|
| KK-01-01 | Kopi Susu Gula Aren | 3.31x | 3.98x | 4.94x | 3.09x | 3.73x | 4.66x |
| KK-01-02 | Kopi Susu Original | 3.24x | 3.92x | 4.80x | 3.06x | 3.72x | 4.60x |
| KK-01-03 | Black Coffee (Americano) | 3.05x | 3.60x | 4.31x | 3.21x | 3.97x | 5.05x |
| KK-01-04 | Cold Brew Original | 3.23x | 3.87x | 4.77x | 3.08x | 3.73x | 4.67x |
| KK-01-05 | Kopi Susu Pandan | 3.37x | 4.10x | 5.10x | 3.33x | 4.17x | 5.37x |
| KK-01-06 | Caramel Latte | 3.35x | 4.05x | 5.07x | 3.29x | 4.07x | 5.28x |
| KK-01-07 | Oat Milk Latte | 3.29x | 3.97x | 4.91x | 3.06x | 3.69x | 4.58x |
| KK-02-01 | Arabika Gayo Beans | 7.51x | 16.28x | — | 5.80x | 10.22x | 32.57x |
| KK-03-01 | Kopi Susu Gula Aren Sachet | 3.14x | 3.72x | 4.51x | 2.94x | 3.50x | 4.28x |
| KK-01-01x6 | Kopi Susu Gula Aren 6-Pack | 3.77x | 4.78x | 6.36x | 3.38x | 4.23x | 5.53x |
| KK-01-02x6 | Kopi Susu Original 6-Pack | 3.72x | 4.72x | 6.21x | 3.36x | 4.23x | 5.50x |

Full detail: [`results/unit_economics_preview.csv`](../results/unit_economics_preview.csv) and [`results/promo_plan.csv`](../results/promo_plan.csv). Regenerate with `python -m src.unit_economics`.

## Sources

Accessed 28 November 2026.

- Shopee admin fee 2026 by category, order processing fee: [kiakrikil.com – Biaya Admin Shopee 2026](https://kiakrikil.com/?p=1800); [Katadata – Biaya Admin Seller Shopee Berubah Mulai Januari 2026](https://katadata.co.id/amp/digital/e-commerce/6937d0df005bd/biaya-admin-seller-shopee-berubah-mulai-januari-2026-ada-tambahan-biaya-baru/)
- Shopee Free Shipping XTRA from 2 May 2026: [Bisnis.com – Mulai 2 Mei, Ini Aturan Baru Gratis Ongkir Shopee](https://teknologi.bisnis.com/read/20260502/84/1970767/mulai-2-mei-ini-aturan-baru-gratis-ongkir-shopee); [Katadata – Shopee Naikkan Biaya Gratis Ongkir](https://katadata.co.id/amp/digital/e-commerce/69dc895b0656c/shopee-naikkan-biaya-gratis-ongkir-ke-penjual-mulai-2-mei-bersifat-opsional)
- Shopee Promo XTRA+: [BigSeller – Promo XTRA+ Shopee Idul Fitri 2026](https://www.bigseller.com/blog/articleDetails/4391/promo-xtra-plus-shopee-idul-fitri.htm)
- Shopee pre-order and SPayLater fees: [Metro TV News – Shopee Kerek Biaya Admin Mulai 2026](https://www.metrotvnews.com/read/NxGCP3en-shopee-kerek-biaya-admin-mulai-2026-segini-nominalnya)
- Shopee vs TikTok mandatory and optional fees: [Bisnis.com – Biaya Wajib Seller, TikTok Shop vs Shopee](https://teknologi.bisnis.com/read/20260521/266/1975364/biaya-wajib-seller-tiktok-shop-vs-shopee-siapa-paling-banyak)
- TikTok Shop dynamic commission cap Rp60,000 from 16 Sep 2026, food & beverage rate: [Metro TV News – Komisi TikTok Shop Dipangkas](https://www.metrotvnews.com/read/k8oCQyP4-komisi-tiktok-shop-dipangkas-maksimal-rp60-ribu-item); [Katadata – Biaya Admin TikTok Shop Tokopedia Turun](https://katadata.co.id/digital/e-commerce/6aab834bb86d3/biaya-admin-tiktok-shop-tokopedia-turun-jadi-maksimal-rp60-ribu-ini-hitungannya)
- TikTok Shop platform commission, logistics service fee, GMV Max discount, Growth Xtra: [Katadata – TikTok Shop Tokopedia Sesuaikan Biaya Admin per 18 Mei](https://katadata.co.id/amp/digital/e-commerce/6a0a8ae3741b3/tiktok-shop-tokopedia-sesuaikan-biaya-admin-seller-per-18-mei-ada-yang-naik)
- TikTok Shop order processing fee: [Bisnis.com – Tokopedia-TikTok Mulai Berlakukan Biaya Rp1.250](https://teknologi.bisnis.com/read/20250811/266/1901232/tokopedia-tiktok-mulai-berlakukan-biaya-seller-rp1250-per-transaksi-hari-ini)
- TikTok Shop logistics service fee: [Bisnis.com – TikTok Shop Terapkan Biaya Layanan Logistik](https://teknologi.bisnis.com/read/20260411/84/1965860/tiktok-shop-terapkan-biaya-layanan-logistik-baru-bagi-penjual-per-1-mei-2026); [Kontan – Platform E-Commerce Kerek Biaya Layanan Logistik](https://industri.kontan.co.id/news/platform-e-commerce-kerek-biaya-layanan-logistik-segini-besarannya)
- TikTok Shop failed delivery / return fee: [Bisnis.com – TikTok Shop Bebankan Biaya Pengiriman Gagal dan Retur](https://teknologi.bisnis.com/read/20260531/266/1977373/tiktok-shop-bebankan-biaya-pengiriman-gagal-dan-retur-ke-seller)
- UMKM 50% fee discount: [Bisnis.com – Diskon 50% Biaya Admin Berlaku Permanen bagi UMKM](https://teknologi.bisnis.com/read/20261023/84/2015022/diskon-50-biaya-admin-shopee-lazada-cs-berlaku-permanen-bagi-umkm-produk-lokal)

Fees change often. Before reusing these numbers, check the latest figures in Shopee Seller Centre and TikTok Shop Seller Center.
