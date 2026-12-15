# Executive Summary

**Kopi Kipi** is a fictional coffee brand that sells on Shopee and TikTok Shop and spends about **Rp70 million a month on ads**. The ads dashboards say almost every campaign is profitable. This project checks that claim in three steps and turns the answers into decisions a seller can act on.

![Dashboard ROAS vs incremental ROAS vs break-even, per channel](figures/p2_dashboard_vs_incremental.png)

## Three questions, three answers

**1. Are our ads profitable? Only if they clear a higher bar than most sellers use.**
After discounts, platform fees, packing and product cost, only 27-29% of each sale is left to pay for ads. An ad breaks even at a ROAS of about **3.4-3.7x** on normal days and about **6x on double dates**. By the dashboard's numbers, nine of eleven products look profitable.

**2. Is the dashboard ROAS real? No. It overstates every channel by 1.4x to 2.9x.**
Dashboards credit ads with sales that would have happened anyway. A marketing mix model, which looks at total store sales, finds that about half of sales come without any ads. TikTok Product GMV Max shows **7.0x on the dashboard but about 3.2x incremental**, just under break-even. Moving budget on these estimates before testing would have **lost about Rp50 million a year**. A 12-week spend test fixed the estimates and turned the same move into a gain of about Rp48 million a year.

**3. If we change the budget, what happens to sales and profit? They move in opposite directions.**
For December 2026, spending **30% more** on ads adds about **Rp58 million of sales but loses about Rp5 million of profit**. Spending **30% less** loses about Rp53 million of sales but **adds about Rp7.5 million of profit**, with more than 99% confidence. The forecast was tested on three past months: it missed monthly sales by about 1%, while a standard sales-only forecast missed double-date sales by more than half.

## Recommendations

1. **Judge ads on incremental ROAS against break-even, not on dashboard ROAS.** Set break-even per product, platform and promo period.
2. **Set GMV Max targets per promo period**: about 7x on normal days, 9x on payday and 24x on double dates for TikTok. On double dates the campaign brings the buyers, so spend less on GMV Max, not more.
3. **Cut the channels that earn below break-even, in steps.** Start with TikTok LIVE GMV Max and Shopee GMV Max, and measure each step.
4. **Run a spend test before moving budget** whenever the model's range is too wide to decide.
5. **Plan the budget on profit, not sales.** The plan with the most sales was the least profitable.

## How far to trust this

All data is synthetic, generated from known "true" effects. Every estimate was checked against that answer key: the models recovered most of the important effects, and the answer key ranks the budget plans in the same order. With real data there is no answer key, so the same methods would need a spend test to confirm them. Details and limitations are in the [README](README.md).
