# Business insights

All figures come from `python -m src.main report` run on the synthetic 2025 dataset
(`reports/business_questions.md` has every table; `reports/analysis_results.json` the raw results).
Revenue means net revenue of completed orders. The dataset is synthetic, so these findings demonstrate
the analysis rather than describe a real business.

## Headline numbers

| Metric | Value |
|---|---|
| Completed orders | 810 of 1,020 (79.4 %) |
| Net revenue | €186,856.77 |
| Discounts given | €8,930.73 (4.6 % of gross) |
| Average completed order value | €230.69 |
| Buying customers | 128 of 150 registered |
| Order value excluded (cancelled + refunded) | €41,410.08 |

## What the data shows

**1. Revenue is seasonal and back-loaded.** Q4 brings €73,050.72, 71.6 % more than Q3, and half of the
year's revenue is only reached in August. November is the peak month (€31,029.12). December has the most
orders (122) but the lowest average order value (€181.07): many smaller orders.
*Action:* plan stock and staffing for Q4; test bundles in December to lift basket value.

**2. Two categories and two products carry the business.** Electronics (33.8 %) and Home & Kitchen
(28.1 %) earn 61.9 % of revenue. The Stand Mixer alone earns 21.4 % of revenue and leads Home & Kitchen
by €34,811.54. *Action:* protect availability of the top products; the dependency on one product is a
risk worth monitoring.

**3. Volume and value are different lists.** Four of the ten best-selling products by units (for example
the 1000-Piece Puzzle) are not in the revenue top 10. *Action:* use low-price volume items as add-ons to
higher-value baskets.

**4. Revenue is concentrated in a minority of customers.** 18.8 % of buying customers generate half of
revenue, and the top quarter generates 59.7 %. The ten most valuable customers account for 25.7 %.
*Action:* a retention or loyalty programme for the top tier has the most revenue at stake.

**5. Cancellations and refunds cost more in some categories.** Home & Kitchen loses 21.3 % of its order
value to cancellations and refunds, against 13.3 % in Electronics. 63 pending orders (€15,092.84) can
still convert. *Action:* investigate Home & Kitchen returns (delivery damage, product descriptions).

**6. Bigger baskets are worth much more.** 52.2 % of completed orders contain one product (average
€124.59); orders with four products average €458.72. *Action:* cross-selling has clear headroom.

**7. Discounts are frequent but modest.** 43.3 % of completed order lines are discounted, costing
€8,930.73; the 10 % level costs the most. *Action:* measure whether discounted lines bring incremental
orders before widening promotions.

**8. Markets.** France, Germany and the UK generate 58.0 % of revenue. Electronics leads in 7 of 11
countries; Home & Kitchen leads in Germany, Belgium, Ireland and Portugal.

**9. Dormant sign-ups.** 18 registered customers have never ordered (6 signed up in 2025). Conversion to a
first completed order is 88.7 % for the 2023 cohort and 77.5 % for 2025. *Action:* a welcome or
re-activation campaign.

**10. No weekday effect, no dead stock.** Orders range only from 106 (Saturday) to 127 (Sunday); every
product sold at least 25 units, so the slowest movers are low-volume, not unsold.

## Data quality findings

On `data/quality_test`, the pipeline rejected exactly the 49 injected rows (11 customers, 7 products,
11 orders, 20 order lines) with the expected codes, loaded the 2,968 valid rows, and left the database
identical to the clean load. After loading, `PRAGMA integrity_check` returns `ok`, `foreign_key_check`
finds 0 violations and no order lacks order lines. See `reports/data_quality_report.md`.
