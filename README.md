# Kopi Kipi E-commerce Marketing Analytics

> **Status:** work in progress. Part 1 is in development.

A three-part marketing analytics case study for **Kopi Kipi**, a fictional coffee brand that sells on **Shopee** and **TikTok Shop by Tokopedia**. The series answers three questions every marketplace seller faces:

| Part | Topic | Question | Notebook |
|---|---|---|---|
| 1 | Break-even ROAS | Are our ads actually profitable? | `notebooks/01_break_even_roas.ipynb` |
| 2 | Marketing Mix Model (MMM) | Is dashboard ROAS real, and which channels actually drive sales? | `notebooks/02_marketing_mix_model.ipynb` |
| 3 | Forecasting & scenarios | If we change the budget, what happens to sales *and* profit? | `notebooks/03_forecasting_scenarios.ipynb` |

The three parts connect: the break-even ROAS from Part 1 is compared with the incremental ROAS estimated in Part 2, and both feed the profit forecast for each budget scenario in Part 3.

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

To be completed as each part is published.

## License

[MIT](LICENSE)
