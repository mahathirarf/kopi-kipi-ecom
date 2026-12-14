# Kopi Kipi E-commerce Marketing Analytics

> **Short on time?** Read the one-page [Executive Summary](EXECUTIVE_SUMMARY.md).

A three-part marketing analytics case study for **Kopi Kipi**, a fictional coffee brand that sells on **Shopee** and **TikTok Shop by Tokopedia**. The series answers three questions every marketplace seller faces:

| Part | Topic | Question | Notebook |
|---|---|---|---|
| 1 | Break-even ROAS | Are our ads actually profitable? | [01_break_even_roas.ipynb](notebooks/01_break_even_roas.ipynb) |
| 2 | Marketing Mix Model (MMM) | Is dashboard ROAS real, and which channels actually drive sales? | [02_marketing_mix_model.ipynb](notebooks/02_marketing_mix_model.ipynb) |
| 3 | Forecasting & scenarios | If we change the budget, what happens to sales *and* profit? | [03_forecasting_scenarios.ipynb](notebooks/03_forecasting_scenarios.ipynb) |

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

## Part 2: Is dashboard ROAS real?

**Notebook:** [notebooks/02_marketing_mix_model.ipynb](notebooks/02_marketing_mix_model.ipynb)

A dashboard credits an ad with every order from a buyer who clicked or saw it, including orders that would have happened anyway. A **marketing mix model** looks at the whole store's daily GMV instead and asks which movements line up with spend after accounting for campaigns, promos, weekends and the trend. What is left over is the **incremental** effect of each channel.

One Bayesian model per platform (PyMC-Marketing), on 730 days of store GMV. Ads enter as spend, affiliate as the number of videos live, promos as the discount and voucher offered, and campaign days as flags. Because the data is synthetic, every estimate is checked against the true value.

![Dashboard ROAS vs incremental ROAS vs break-even, per channel](figures/p2_dashboard_vs_incremental.png)

**Findings**

- **The dashboard overstates every channel, by 1.4x to 2.9x.** TikTok Product GMV Max has a dashboard ROAS of 7.0x but an incremental ROAS of about **3.2x**, just under its 3.7x break-even. TikTok LIVE GMV Max: 4.0x on the dashboard, about **1.4x** incremental.
- **About half of sales would happen anyway.** Baseline (brand, repeat buyers, organic) is 53% of Shopee GMV and 46% of TikTok GMV. Promo depth adds 17-21%, ads 13-15%, campaign days 7-11%, affiliate 3% on Shopee and 13% on TikTok.
- **No channel qualifies to scale up.** TikTok LIVE GMV Max and affiliate on today's commission terms lose money (cut or fix). The Shopee ad channels and TikTok Product GMV Max need a test before any budget moves.
- **On Shopee, the honest first answer was "we can't tell".** Shopee ad spend rises and falls with campaigns, so the model could not separate the two: Shopee GMV Max came out at 4.4x with an interval from 1.5x to 7.1x (true value: 2.5x).
- **Reallocating on those numbers would have lost money.** Moving the same budget by the model's best guess put 36% more into Shopee GMV Max. The model expected a gain of Rp62k contribution a day; checked against the true response curves, the plan **loses about Rp137k a day** (about Rp50 million a year).
- **A 12-week spend experiment fixes it.** Setting each Shopee ad channel to 0x, 1x or 2x spend each week, outside campaign days, narrows Shopee GMV Max to 1.3-4.1x. The same optimiser then cuts it by 43% and moves the money to TikTok Product GMV Max and Shopee auto ads: a **gain of about Rp131k a day** (about Rp48 million a year). The test costs about Rp8.4 million and pays back in about two months.
- **GMV Max targets have to be set per promo period.** GMV Max optimises on dashboard ROAS, so the target is break-even × the dashboard's inflation factor (dashboard ROAS ÷ incremental ROAS on the same days). For TikTok GMV Max the factor is about 2.0 on normal days, 2.2 on payday and 4.2 on double dates, giving targets of about **7x, 9x and 24x**. On double dates the campaign brings the buyers; the honest move is to spend less on GMV Max, not more.
- **Two common shortcuts make ads look 3-4x better than they are.** Without campaign flags, TikTok Product GMV Max comes out at 12.8x; a simple regression of sales on spend says 11.1x. The true value is 3.5x.

![Reallocating before and after the experiment, checked against the true response](figures/p2_reallocation_check.png)

**Tools for the seller:** incremental ROAS per channel with a probability of being above break-even, marginal ROAS (what the next rupiah earns), a decision rule per channel (scale up / keep / cut or fix / test first), GMV Max target ROAS per promo period, and a reallocated budget that Part 3 uses as one of its scenarios.

The model is sharp where spend moved on its own and vague where it moved with campaigns. An MMM gives ranges, not single numbers. When the range is too wide to decide, run a test before moving the budget.

## Part 3: If we change the budget, what happens to sales and profit?

**Notebook:** [notebooks/03_forecasting_scenarios.ipynb](notebooks/03_forecasting_scenarios.ipynb)

A sales forecast is only useful for planning if it changes when the plan changes. The Part 2 marketing mix model has spend, promos and campaign days inside it, so it can forecast December under different ad budgets. Each forecast is turned into profit with the Part 1 margins: contribution = GMV × contribution margin of that promo period − ad spend.

Before trusting it, the model is tested on months it has not seen (a rolling backtest: train to the end of August, forecast September; repeat for October and November) against a plain time-series forecast (ETS, weekly seasonality and trend, sales history only).

![Change in December sales and contribution for each budget scenario, with the answer key](figures/p3_sales_vs_profit.png)

**Findings**

- **The plan with the most sales is the least profitable.** Spending 30% more on ads in December (Rp21 million) brings about **Rp58 million more sales but about Rp5 million less contribution**, with only an 8% chance of beating business as usual. The extra spend earns about 2.8x incremental ROAS, below the 3.7-4.0x needed to break even.
- **Cutting the budget by 30% is the most profitable plan.** It loses about Rp53 million of sales but **adds about Rp7.5 million of contribution** (94% range +Rp2.6 to +11.9 million; better than business as usual with more than 99% probability). The optimiser cuts the weakest channels hardest: Shopee GMV Max, TikTok LIVE GMV Max and Shopee shop + live ads are halved; TikTok Product GMV Max is trimmed by about 10%.
- **Reallocating the same budget is a safe, small gain:** about +Rp2 million of contribution, with a 77% chance of beating business as usual.
- **The answer key agrees.** Run forward with each plan's spend, the true December gives the same profit ranking (cut > reallocate > business as usual > scale up), and every true change is inside the forecast's 94% range.
- **December 2026 is forecast at Rp1.76 billion of sales** (94% range Rp1.71-1.82 billion) under business as usual, with 12.12 as the biggest day: about Rp79 million on Shopee and Rp57 million on TikTok Shop.
- **A forecast without spend inside can't plan.** In the backtest the MMM missed monthly totals by about 1% (ETS: 2-4%) and double dates by 3-8%. ETS missed double dates by about 58%, because it treats them as random spikes, and its forecast stays the same whether the budget doubles or goes to zero.

![December 2026 forecast under business as usual](figures/p3_december_forecast.png)

**Tools for the seller:** a daily forecast with ranges that moves with the ad plan, a scenario table (sales, contribution and the probability of beating the current plan) for any total budget, and a backtest to check the forecast before relying on it.

Planning the ad budget on sales alone rewards the wrong plan. Forecast sales and profit together, with ranges, and treat a large cut as something to roll out in steps and measure, because the model cannot see long-term effects such as repeat buyers.

## Beyond coffee

Nothing here is specific to coffee. Any seller on Shopee, TikTok Shop, Tokopedia or Lazada faces the same three questions, and the same steps answer them:

1. Work out what is left of each sale after discounts, platform fees and product cost, and set break-even ROAS from it, per product, platform and promo period.
2. Measure what ads add on top of sales that would happen anyway (a marketing mix model on store-level daily data), and test spend where the model can't tell.
3. Forecast sales and profit for each budget plan before choosing one.

The inputs are data a seller already has: daily orders and settlement reports, ad spend per channel, the promo calendar and the platform fee schedule.

## Skills demonstrated

| Area | What the project shows |
|---|---|
| Unit economics | Contribution margin and break-even ROAS per SKU, platform and promo period from real Shopee and TikTok Shop fee structures |
| Bayesian modelling | Marketing mix model (PyMC-Marketing) with adstock and saturation, diagnostics, recovery checks against known true values |
| Causal thinking | Dashboard attribution vs incremental effect, confounding by campaign days, common modelling shortcuts that inflate ROAS |
| Experiment design | A 12-week spend test to separate ads from campaigns, with its cost and payback |
| Forecasting | Rolling-origin backtest against an ETS benchmark, prediction intervals and their coverage |
| Optimisation & scenarios | Budget reallocation under constraints, scenarios judged on profit with uncertainty |
| Communication | Findings written for sellers, decision rules, honest limitations |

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
│   ├── mmm.py                    # Part 2: fit one MMM per platform, diagnostics, recovery check
│   ├── mmm_analysis.py           # Part 2: response curves, decision rule, budget reallocation, GMV Max targets
│   ├── mmm_experiments.py        # Part 2: simulated Shopee spend experiment, common-mistake model
│   ├── forecast.py               # Part 3: rolling backtest vs ETS, December forecast, budget scenarios
│   ├── plot_style.py             # shared chart style
│   ├── build_assumptions_workbook.py  # builds the Excel model and CSV tables
│   └── utils.py                  # shared helpers (paths, formatting)
├── data/
│   ├── raw/                      # daily data per SKU per platform
│   └── processed/                # store-level data, calendars, answer key
├── notebooks/                    # one notebook per part, run in order
├── models/                       # fitted MMM traces (created by src.mmm, not committed)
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

# Part 2: fit the marketing mix models (about 4 minutes each step on a laptop)
python -m src.mmm
python -m src.mmm_experiments

# Part 3: backtest (about 10 minutes) and December scenarios (about 5 minutes)
python -m src.forecast backtest
python -m src.forecast december

jupyter lab
```

## Tools

pandas · NumPy · Matplotlib · PyMC-Marketing (Bayesian MMM) · statsmodels

## Limitations

- Kopi Kipi is fictional and all data is synthetic. Results show how the methods work and what they reveal, not facts about a real brand.
- Fees are the real Shopee and TikTok Shop fees for a non-mall food & beverage store as of November 2026, applied to the whole two-year period. HPP values are estimates.
- Part 1: break-even ROAS covers contribution only (no fixed costs such as team or warehouse). Orders are treated as single-SKU. Differences in dashboard ROAS between SKUs come from assumed conversion rates.
- Part 2: the model has the same structure as the data generator (geometric adstock, logistic saturation), so recovery is a best case; with real data the shape of the response is itself uncertain. Noise is 9% of daily GMV and there is no cross-platform effect.
- Part 2: some effects are not recovered well. Shopee affiliate is underestimated (about Rp208k per video against a true Rp390k), the Shopee voucher effect is about twice the true value, and the two small Shopee ad channels stay uncertain even after the experiment (shop + live ads: model 2.0x, true 5.0x). Channels this small need their own test.
- Part 2: the experiment is simulated by recomputing GMV with the true ad response, so it shows what a test would reveal, not the practical frictions of running one. Using affiliate commission as a model input is explained but not demonstrated, because in this data commission is tied only to video-attributed sales.
- Part 2: GMV Max targets are per channel and promo period, not per SKU (the model is store-level), and their intervals are wide (TikTok normal day: about 4x to 10x). The inflation factor can change once the target changes, so targets are a starting point to re-measure.
- Part 3: the forecast inherits the Part 2 model, so the same best-case caveat applies; the close match with the answer key for December partly reflects that. The backtest, which includes real noise, is the fairer test of accuracy.
- Part 3: the model assumes the same amount of noise every day, but TikTok's noise grows with the store (about +60% over two years). Its 94% range is too narrow: in the backtest it held 84% of TikTok days (Shopee: 94%).
- Part 3: December inputs are a plan, not known values. Flash sales enter at their expected rate, and the trend is extended in a straight line. The truth check uses the generator's expected values without day-to-day noise.
- Part 3: the optimiser plans on average spend levels and moves each channel by one multiplier across all day types. Affiliate, fixed costs and stock limits are left out because they are the same in every scenario.
- Part 3: the model sees one month at a time. It cannot see effects that build over months (new customers who come back, search ranking, platform rewards for ad spend), which would make cuts look better than they are in the long run.

## License

[MIT](LICENSE)
