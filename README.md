# Kopi Kipi E-commerce Marketing Analytics

> **Status:** work in progress. Part 1 is complete; Parts 2 and 3 are in development.

A three-part marketing analytics case study for **Kopi Kipi**, a fictional coffee brand that sells on **Shopee** and **TikTok Shop by Tokopedia**. The series answers three questions every marketplace seller faces:

| Part | Topic | Question | Notebook |
|---|---|---|---|
| 1 | Break-even ROAS | Are our ads actually profitable? | [01_break_even_roas.ipynb](notebooks/01_break_even_roas.ipynb) |
| 2 | Marketing Mix Model (MMM) | Is dashboard ROAS real, and which channels actually drive sales? | `notebooks/02_marketing_mix_model.ipynb` |
| 3 | Forecasting & scenarios | If we change the budget, what happens to sales *and* profit? | `notebooks/03_forecasting_scenarios.ipynb` |

The three parts connect: the break-even ROAS from Part 1 is compared with the incremental ROAS estimated in Part 2, and both feed the profit forecast for each budget scenario in Part 3.

## Part 1: Are our ads actually profitable?

**Notebook:** [notebooks/01_break_even_roas.ipynb](notebooks/01_break_even_roas.ipynb)

An ad breaks even when the GMV it brings covers its own cost out of what is left of each sale after discounts, platform fees, packing and the product cost. That sets a **break-even ROAS** for every product, platform and promo period.

![GMV Max dashboard ROAS vs break-even ROAS by SKU](figures/p1_dashboard_vs_bep.png)

**Findings**

- **Only 27-29% of a sale is left to pay for ads.** Kopi Kipi's best-seller is a Rp17,500 bottle. After the promo, platform fees, packing and product cost, it keeps Rp4,249 per bottle on Shopee and Rp4,586 on TikTok Shop. Break-even ROAS is **3.7x on Shopee and 3.4x on TikTok Shop**.
- **Promotions raise the bar by about 60%.** On a double date (20% off plus a 7.5% voucher), break-even ROAS rises to **6.0x on Shopee and 5.6x on TikTok Shop**, so GMV Max targets must move with the promo calendar.
- **The dashboard says almost everything is profitable.** For nine of eleven SKUs, GMV Max dashboard ROAS is 1.5-2.4x break-even. The new Oat Milk Latte and the specialty beans lose money on Shopee even by the dashboard's own numbers, and the Oat Milk Latte launch takes 17% of TikTok GMV Max spend against a 10% cap.
- **Shopee and TikTok take their cut differently.** Shopee charges more as a percentage of price (22.5%), TikTok more per order (about Rp3,300). TikTok leaves a higher margin for most products, but not for cheap items bought in small baskets.

**Tools for the seller:** GMV Max target ROAS per SKU and promo period (break-even × 1.2), a launch rule for new products (at least 0.8× break-even, 8 weeks, 10% of budget), and a minimum-price calculator so no product is sold at a loss.

A dashboard ROAS above break-even is necessary but not sufficient: platforms also credit ads with sales that would have happened anyway. Part 2 measures how much of that GMV the ads actually caused.

## About the data

Kopi Kipi is not a real brand, and **all data in this repository is synthetic**. It is generated from known "true" effects (ad response curves, carry-over, campaign and promo effects), which means the models can be checked against the truth. That is something real-world data never allows.

- Period: 2 years of daily data (29 Nov 2024 – 28 Nov 2026)
- Products: 11 SKUs across shelf-stable ready-to-drink bottles, an instant sachet, roasted beans, and 6-packs
- Platforms: Shopee and TikTok Shop, modelled separately
- Platform fees follow the real Shopee and TikTok Shop fee structures as of November 2026, applied to the whole period as a simplification. Every fee (mandatory or optional, with its source) and the promo plan are listed in [docs/fee_assumptions.md](docs/fee_assumptions.md), as CSV tables in [docs/tables/](docs/tables/), and as a live Excel model in [docs/kopikipi_assumptions.xlsx](docs/kopikipi_assumptions.xlsx)

The generated data is committed under `data/`, so the notebooks can be opened without running the generator. Every file and column is described in [docs/data_dictionary.md](docs/data_dictionary.md), including the **answer key** (the true effects) used to check the models. To regenerate the data, see [How to run](#how-to-run).

## Repository structure

```
kopi-kipi-ecom/
├── config/kopikipi_config.yaml   # SKUs, fees, true effects, random seed
├── docs/
│   ├── fee_assumptions.md        # platform fees, promo plan, assumptions and sources
│   ├── data_dictionary.md        # every data file and column, and the answer key
│   ├── kopikipi_assumptions.xlsx # same assumptions as a live Excel model
│   └── tables/                   # the same tables as CSV (viewable on GitHub)
├── src/
│   ├── generate_data.py          # config -> synthetic data
│   ├── validate_data.py          # automatic checks on the generated data
│   ├── unit_economics.py         # promo plan, margins and break-even ROAS per SKU
│   ├── plot_style.py             # shared chart style
│   ├── build_assumptions_workbook.py  # builds the Excel model and CSV tables
│   └── utils.py                  # shared helpers (paths, formatting)
├── data/
│   ├── raw/                      # daily data per SKU per platform
│   └── processed/                # store-level data, calendars, answer key
├── notebooks/                    # one notebook per part, run in order
├── results/                      # outputs passed between notebooks
└── figures/                      # final charts
```

Data flows one way: `config` → `generate_data.py` → `data/` → Notebook 1 → Notebook 2 → Notebook 3. Each notebook reads the previous one's outputs from `results/`.

## How to run

Requires **Python 3.12+**.

```bash
git clone https://github.com/mahathirarf/kopi-kipi-ecom.git
cd kopi-kipi-ecom
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# optional: regenerate the synthetic data (fixed seed, reproducible) and run the checks
python -m src.generate_data
python -m src.validate_data

jupyter lab
```

## Tools

pandas · NumPy · Matplotlib · PyMC-Marketing (Bayesian MMM) · statsmodels

## Limitations

- Kopi Kipi is fictional and all data is synthetic. Results show how the methods work and what they reveal, not facts about a real brand.
- Fees are the real Shopee and TikTok Shop fees for a non-mall food & beverage store as of November 2026, applied to the whole two-year period. HPP values are estimates.
- Part 1: break-even ROAS covers contribution only (no fixed costs such as team or warehouse). Orders are treated as single-SKU. Differences in dashboard ROAS between SKUs come from assumed conversion rates.
- Limitations of Parts 2 and 3 will be added when they are published.

## License

[MIT](LICENSE)
