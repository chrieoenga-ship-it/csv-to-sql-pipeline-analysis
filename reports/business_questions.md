# Business analysis results

Generated 2026-11-29T08:51:28+00:00 from `database/retail.db` (ETL run `20261129T085128Z-d9f05e`). All amounts in EUR.

Revenue rule: recognised revenue is the net amount (after line discounts) of **completed** orders. Pending, cancelled and refunded orders are shown separately and never counted as revenue.

| # | Question | Rows | Time (ms) |
|---|---|---|---|
| [q01_revenue_summary](#q01-revenue-summary) | How much revenue did completed orders generate, before and after discounts, and what is the average order value? | 1 | 1.02 |
| [q02_monthly_revenue](#q02-monthly-revenue) | How do completed orders and net revenue develop month by month? | 12 | 1.24 |
| [q03_revenue_by_category](#q03-revenue-by-category) | Which categories generate the most net revenue, and what share of the total does each represent? | 6 | 1.34 |
| [q04_top_products_revenue](#q04-top-products-revenue) | Which ten products bring in the most net revenue? | 10 | 0.94 |
| [q05_top_products_units](#q05-top-products-units) | Which ten products sell the most units, regardless of price? | 10 | 0.87 |
| [q06_top_customers](#q06-top-customers) | Who are the ten most valuable customers, and how often do they order? | 10 | 1.75 |
| [q07_revenue_by_country](#q07-revenue-by-country) | How are customers, completed orders and revenue spread across countries? | 11 | 1.71 |
| [q08_payment_methods](#q08-payment-methods) | How do customers pay, and does the average order value differ by payment method? | 4 | 1.61 |
| [q09_order_status](#q09-order-status) | How many orders end up completed, pending, cancelled or refunded, and how much order value sits in each status? | 4 | 1.52 |
| [q10_lost_value_by_category](#q10-lost-value-by-category) | Which categories lose the most value to cancelled and refunded orders? | 6 | 1.06 |
| [q11_customers_without_orders](#q11-customers-without-orders) | Which registered customers have not placed any order at all? | 18 | 0.21 |
| [q12_repeat_customers](#q12-repeat-customers) | How many buying customers came back for a second completed order, and how much revenue do they account for? | 2 | 1.71 |
| [q13_discount_impact](#q13-discount-impact) | How often are discounts used, how large are they, and what do they cost? | 5 | 0.77 |
| [q14_weekday_pattern](#q14-weekday-pattern) | On which days of the week do customers place the most completed orders? | 7 | 1.69 |
| [q15_quarterly_growth](#q15-quarterly-growth) | How does net revenue change from one quarter to the next? | 4 | 1.11 |
| [q16_signup_cohorts](#q16-signup-cohorts) | How many customers signed up each year, and what share of them has placed at least one completed order? | 3 | 6.14 |
| [q17_time_to_first_order](#q17-time-to-first-order) | How long do customers take between signing up and placing their first order (any status, within the 2025 order data)? | 1 | 0.45 |
| [q18_slow_movers](#q18-slow-movers) | Which five products sell the fewest units in completed orders (candidates for review)? | 5 | 1.98 |
| [q19_basket_size](#q19-basket-size) | How many distinct products and units does a completed order contain on average, and how is that distributed? | 4 | 1.53 |
| [q20_top_category_per_country](#q20-top-category-per-country) | Which category earns the most revenue in each country? | 11 | 1.34 |
| [a01_cumulative_revenue](#a01-cumulative-revenue) | How does revenue accumulate through the year, and what does the 3-month moving average show? | 12 | 1.02 |
| [a02_month_over_month](#a02-month-over-month) | By how much does each month's revenue rise or fall compared with the previous month? | 12 | 0.79 |
| [a03_product_rank_in_category](#a03-product-rank-in-category) | Which product leads each category, and how far ahead of the runner-up is it? | 12 | 1.04 |
| [a04_customer_value_tiers](#a04-customer-value-tiers) | If buying customers are split into four equal groups by lifetime value, how much revenue does each group contribute? | 4 | 1.75 |
| [a05_pareto_customers](#a05-pareto-customers) | What share of buying customers generates 50 % and 80 % of revenue? | 2 | 3.55 |

## q01_revenue_summary

**Recognised revenue summary.** How much revenue did completed orders generate, before and after discounts, and what is the average order value?

**Finding:** 810 completed orders produced €186,856.77 of net revenue after €8,930.73 of discounts (4.6 % of gross); the average completed order is worth €230.69.

| completed_orders | units_sold | gross_revenue | discounts_given | net_revenue | average_order_value |
|---|---|---|---|---|---|
| 810 | 2286 | 195,787.50 | 8,930.73 | 186,856.77 | 230.69 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q01_revenue_summary.csv`

## q02_monthly_revenue

**Monthly revenue trend.** How do completed orders and net revenue develop month by month?

**Finding:** Revenue peaks in 2025-11 (€31,029.12) and is lowest in 2025-02 (€9,319.45). 2025-12 has the most completed orders (122) but a lower average order value (€181.07).

| order_month | completed_orders | net_revenue | average_order_value |
|---|---|---|---|
| 2025-01 | 57 | 13,932.82 | 244.44 |
| 2025-02 | 46 | 9,319.45 | 202.60 |
| 2025-03 | 55 | 12,760.94 | 232.02 |
| 2025-04 | 54 | 10,419.46 | 192.95 |
| 2025-05 | 64 | 11,853.84 | 185.22 |
| 2025-06 | 62 | 12,947.01 | 208.82 |
| 2025-07 | 55 | 18,287.42 | 332.50 |
| 2025-08 | 57 | 10,978.98 | 192.61 |
| 2025-09 | 62 | 13,306.13 | 214.62 |
| 2025-10 | 72 | 19,931.63 | 276.83 |
| 2025-11 | 104 | 31,029.12 | 298.36 |
| 2025-12 | 122 | 22,089.97 | 181.07 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q02_monthly_revenue.csv`

## q03_revenue_by_category

**Revenue by product category.** Which categories generate the most net revenue, and what share of the total does each represent?

**Finding:** Electronics (33.8 %) and Home & Kitchen (28.1 %) together earn 61.9 % of revenue; Books is the smallest at 6.6 %.

| category | units_sold | net_revenue | revenue_share_pct |
|---|---|---|---|
| Electronics | 390 | 63,249.52 | 33.80 |
| Home & Kitchen | 435 | 52,487.11 | 28.10 |
| Sports & Outdoors | 365 | 30,932.80 | 16.60 |
| Beauty & Personal Care | 319 | 14,776.74 | 7.90 |
| Toys & Games | 388 | 13,065.63 | 7.00 |
| Books | 389 | 12,344.97 | 6.60 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q03_revenue_by_category.csv`

## q04_top_products_revenue

**Top 10 products by revenue.** Which ten products bring in the most net revenue?

**Finding:** Stand Mixer is the top earner with €39,977.95, 21.4 % of all revenue, followed by 4K Action Camera (€30,879.65).

| product_id | product_name | category | units_sold | net_revenue |
|---|---|---|---|---|
| P011 | Stand Mixer | Home & Kitchen | 120 | 39,977.95 |
| P005 | 4K Action Camera | Electronics | 113 | 30,879.65 |
| P017 | Adjustable Dumbbells | Sports & Outdoors | 97 | 17,690.40 |
| P004 | Noise-Cancelling Headphones | Electronics | 81 | 17,125.80 |
| P006 | Mechanical Keyboard | Electronics | 68 | 7,776.65 |
| P014 | Trail Running Shoes | Sports & Outdoors | 56 | 6,753.15 |
| P021 | Hair Dryer Ionic | Beauty & Personal Care | 89 | 6,293.70 |
| P007 | Chef's Knife 20cm | Home & Kitchen | 84 | 5,166.41 |
| P002 | Bluetooth Speaker | Electronics | 51 | 3,811.75 |
| P032 | Strategy Board Game | Toys & Games | 79 | 3,455.03 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q04_top_products_revenue.csv`

## q05_top_products_units

**Top 10 products by units sold.** Which ten products sell the most units, regardless of price?

**Finding:** Stand Mixer also sells the most units (120). 4 of the ten volume leaders are not in the revenue top 10 (for example 1000-Piece Puzzle): they sell often but at low prices.

| product_id | product_name | category | units_sold | orders |
|---|---|---|---|---|
| P011 | Stand Mixer | Home & Kitchen | 120 | 65 |
| P005 | 4K Action Camera | Electronics | 113 | 72 |
| P017 | Adjustable Dumbbells | Sports & Outdoors | 97 | 62 |
| P033 | 1000-Piece Puzzle | Toys & Games | 91 | 56 |
| P021 | Hair Dryer Ionic | Beauty & Personal Care | 89 | 57 |
| P026 | Data Storytelling Guide | Books | 88 | 51 |
| P025 | Practical SQL Handbook | Books | 87 | 52 |
| P007 | Chef's Knife 20cm | Home & Kitchen | 84 | 40 |
| P004 | Noise-Cancelling Headphones | Electronics | 81 | 51 |
| P012 | Linen Tea Towels (3) | Home & Kitchen | 81 | 42 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q05_top_products_units.csv`

## q06_top_customers

**Top 10 customers by lifetime value.** Who are the ten most valuable customers, and how often do they order?

**Finding:** The ten most valuable customers spent €48,099.09 in total (25.7 % of revenue); the leader, C0107, placed 20 completed orders worth €7,105.69.

| customer_id | customer | country | completed_orders | lifetime_value | last_order |
|---|---|---|---|---|---|
| C0107 | Mateo Jones | GB | 20 | 7,105.69 | 2025-11-03 |
| C0018 | Emma Taylor | DE | 22 | 4,926.97 | 2025-12-27 |
| C0039 | Ethan Meyer | DE | 24 | 4,917.05 | 2025-12-21 |
| C0116 | Sofia Martin | FR | 17 | 4,827.65 | 2025-12-27 |
| C0099 | Lea Rossi | BE | 16 | 4,675.39 | 2025-12-29 |
| C0037 | Jonas Kelly | NL | 16 | 4,642.10 | 2025-12-30 |
| C0059 | Pablo Muller | FR | 17 | 4,619.45 | 2025-12-23 |
| C0135 | Liam Muller | NL | 9 | 4,377.47 | 2025-11-25 |
| C0129 | Sofia Dubois | GB | 24 | 4,117.34 | 2025-12-28 |
| C0096 | Hugo Bakker | DE | 12 | 3,889.98 | 2025-12-31 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q06_top_customers.csv`

## q07_revenue_by_country

**Revenue by country.** How are customers, completed orders and revenue spread across countries?

**Finding:** FR, DE, GB generate 58.0 % of revenue. US has the highest average order value (€287.43) from 17 orders.

| country | buying_customers | completed_orders | net_revenue | average_order_value |
|---|---|---|---|---|
| FR | 29 | 184 | 42,490.48 | 230.93 |
| DE | 19 | 154 | 36,372.57 | 236.19 |
| GB | 18 | 128 | 29,509.33 | 230.54 |
| NL | 14 | 87 | 18,218.91 | 209.41 |
| BE | 7 | 46 | 13,055.82 | 283.82 |
| ES | 11 | 55 | 10,502.29 | 190.95 |
| IT | 10 | 50 | 10,434.75 | 208.69 |
| KE | 8 | 36 | 9,039.17 | 251.09 |
| IE | 4 | 23 | 6,191.96 | 269.22 |
| PT | 5 | 30 | 6,155.25 | 205.18 |
| US | 3 | 17 | 4,886.24 | 287.43 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q07_revenue_by_country.csv`

## q08_payment_methods

**Payment methods.** How do customers pay, and does the average order value differ by payment method?

**Finding:** card is used for 54.4 % of orders. cash_on_delivery has the highest completed average order value (€296.70).

| payment_method | orders | share_of_all_orders_pct | completed_orders | completed_aov |
|---|---|---|---|---|
| card | 555 | 54.40 | 446 | 222.03 |
| paypal | 272 | 26.70 | 215 | 220.13 |
| bank_transfer | 114 | 11.20 | 89 | 255.06 |
| cash_on_delivery | 79 | 7.70 | 60 | 296.70 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q08_payment_methods.csv`

## q09_order_status

**Order status breakdown.** How many orders end up completed, pending, cancelled or refunded, and how much order value sits in each status?

**Finding:** 79.4 % of orders complete. Cancelled and refunded orders represent €41,410.08 of order value that is excluded from revenue; 63 pending orders (€15,092.84) could still convert.

| status | orders | share_pct | order_value |
|---|---|---|---|
| completed | 810 | 79.40 | 186,856.77 |
| cancelled | 93 | 9.10 | 26,670.91 |
| pending | 63 | 6.20 | 15,092.84 |
| refunded | 54 | 5.30 | 14,739.17 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q09_order_status.csv`

## q10_lost_value_by_category

**Cancellations and refunds by category.** Which categories lose the most value to cancelled and refunded orders?

**Finding:** Home & Kitchen loses the largest share of order value to cancellations and refunds (21.3 %); Electronics loses the least (13.3 %).

| category | lost_value | all_order_value | lost_share_pct |
|---|---|---|---|
| Home & Kitchen | 15,247.20 | 71,690.69 | 21.30 |
| Sports & Outdoors | 7,327.62 | 41,274.17 | 17.80 |
| Beauty & Personal Care | 3,340.53 | 19,135.16 | 17.50 |
| Books | 2,650.16 | 15,953.50 | 16.60 |
| Toys & Games | 2,301.71 | 16,326.73 | 14.10 |
| Electronics | 10,542.86 | 78,979.44 | 13.30 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q10_lost_value_by_category.csv`

## q11_customers_without_orders

**Customers who never ordered.** Which registered customers have not placed any order at all?

**Finding:** 18 registered customers have never ordered; 6 of them signed up in 2025 and 12 earlier. They are a re-activation audience.

| customer_id | customer | country | signup_date |
|---|---|---|---|
| C0042 | Zoe Martin | US | 2023-01-20 |
| C0108 | Samuel Visser | IT | 2023-03-06 |
| C0023 | Jonas Taylor | FR | 2023-05-03 |
| C0031 | Hugo Odhiambo | DE | 2023-09-23 |
| C0074 | Sofia Kariuki | ES | 2023-09-30 |
| C0069 | Achieng Martin | GB | 2023-10-23 |
| C0111 | Daan Garcia | IE | 2024-04-05 |
| C0021 | Max Laurent | NL | 2024-05-24 |
| C0103 | Ethan Silva | FR | 2024-06-02 |
| C0148 | Otieno Weber | DE | 2024-11-01 |
| C0054 | Elena Smith | FR | 2024-11-14 |
| C0121 | Samuel Moreau | KE | 2024-11-20 |
| C0034 | Oscar Bakker | GB | 2025-02-02 |
| C0132 | Clara Martin | GB | 2025-05-30 |
| C0122 | Liam Kelly | BE | 2025-06-29 |
| C0145 | Felix Jones | FR | 2025-07-12 |
| C0097 | Aoife Bakker | FR | 2025-09-10 |
| C0094 | Ines Navarro | IE | 2025-10-11 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q11_customers_without_orders.csv`

## q12_repeat_customers

**Repeat versus one-time buyers.** How many buying customers came back for a second completed order, and how much revenue do they account for?

**Finding:** 115 of 128 buying customers (89.8 %) placed more than one completed order and account for 99.3 % of revenue.

| segment | customers | completed_orders | net_revenue | revenue_share_pct |
|---|---|---|---|---|
| one-time | 13 | 13 | 1,289.68 | 0.70 |
| repeat | 115 | 797 | 185,567.09 | 99.30 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q12_repeat_customers.csv`

## q13_discount_impact

**Discount levels.** How often are discounts used, how large are they, and what do they cost?

**Finding:** 43.3 % of completed order lines carry a discount, costing €8,930.73 in total; the 10% level costs the most (€3,085.63).

| discount | order_lines | units | gross_revenue | discount_cost | net_revenue |
|---|---|---|---|---|---|
| 0% | 790 | 1318 | 107,616.80 | 0.00 | 107,616.80 |
| 5% | 192 | 310 | 31,099.50 | 1,555.30 | 29,544.20 |
| 10% | 205 | 339 | 30,856.30 | 3,085.63 | 27,770.67 |
| 15% | 141 | 225 | 19,067.70 | 2,860.36 | 16,207.34 |
| 20% | 65 | 94 | 7,147.20 | 1,429.44 | 5,717.76 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q13_discount_impact.csv`

## q14_weekday_pattern

**Orders by day of the week.** On which days of the week do customers place the most completed orders?

**Finding:** Orders are spread fairly evenly across the week: from 106 on Saturday to 127 on Sunday.

| weekday_number | weekday | completed_orders | net_revenue |
|---|---|---|---|
| 1 | Monday | 121 | 29,741.99 |
| 2 | Tuesday | 112 | 20,489.02 |
| 3 | Wednesday | 118 | 26,061.49 |
| 4 | Thursday | 116 | 32,439.63 |
| 5 | Friday | 110 | 24,023.98 |
| 6 | Saturday | 106 | 23,955.48 |
| 0 | Sunday | 127 | 30,145.18 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q14_weekday_pattern.csv`

## q15_quarterly_growth

**Quarterly revenue and growth.** How does net revenue change from one quarter to the next?

**Finding:** 2025-Q4 is the strongest quarter with €73,050.72, 71.6 % above the previous quarter.

| quarter | completed_orders | net_revenue | growth_vs_previous_pct |
|---|---|---|---|
| 2025-Q1 | 158 | 36,013.21 | – |
| 2025-Q2 | 180 | 35,220.31 | -2.20 |
| 2025-Q3 | 174 | 42,572.53 | 20.90 |
| 2025-Q4 | 298 | 73,050.72 | 71.60 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q15_quarterly_growth.csv`

## q16_signup_cohorts

**Sign-up cohorts and conversion.** How many customers signed up each year, and what share of them has placed at least one completed order?

**Finding:** Conversion to a first completed order by sign-up year: 2023 88.7 %, 2024 87.5 %, 2025 77.5 %. The 2025 cohort converts least, partly because it has had less time to buy.

| signup_year | customers | converted | conversion_pct |
|---|---|---|---|
| 2023 | 62 | 55 | 88.70 |
| 2024 | 48 | 42 | 87.50 |
| 2025 | 40 | 31 | 77.50 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q16_signup_cohorts.csv`

## q17_time_to_first_order

**Time from sign-up to first order.** How long do customers take between signing up and placing their first order (any status, within the 2025 order data)?

**Finding:** The median gap between sign-up and first order is 367 days (average 339.2); only 14 of 132 buyers ordered within 30 days. Orders cover 2025 only while sign-ups start in 2023, so long gaps are expected here.

| customers_with_orders | min_days | average_days | median_days | max_days | within_30_days |
|---|---|---|---|---|---|
| 132 | 1 | 339.20 | 367 | 929 | 14 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q17_time_to_first_order.csv`

## q18_slow_movers

**Slowest-selling products.** Which five products sell the fewest units in completed orders (candidates for review)?

**Finding:** Field Guide to Birds sells the fewest units (25). Every product sold at least once, so the slow movers are low-volume rather than dead stock.

| product_id | product_name | category | list_price | units_sold | net_revenue |
|---|---|---|---|---|---|
| P029 | Field Guide to Birds | Books | 19.90 | 25 | 478.59 |
| P022 | Shea Body Butter | Beauty & Personal Care | 14.90 | 27 | 397.82 |
| P020 | Electric Toothbrush | Beauty & Personal Care | 89.00 | 30 | 2,567.65 |
| P003 | USB-C Charger 65W | Electronics | 34.90 | 31 | 1,005.10 |
| P009 | French Press 1L | Home & Kitchen | 29.90 | 33 | 962.77 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q18_slow_movers.csv`

## q19_basket_size

**Basket size.** How many distinct products and units does a completed order contain on average, and how is that distributed?

**Finding:** 52.2 % of completed orders contain a single product (average €124.59); orders with 4 products average €458.72.

| products_in_order | completed_orders | share_pct | average_units | average_order_value |
|---|---|---|---|---|
| 1 | 423 | 52.20 | 1.65 | 124.59 |
| 2 | 229 | 28.30 | 3.22 | 287.07 |
| 3 | 120 | 14.80 | 4.92 | 424.85 |
| 4 | 38 | 4.70 | 6.82 | 458.72 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q19_basket_size.csv`

## q20_top_category_per_country

**Leading category in each country.** Which category earns the most revenue in each country?

**Finding:** Electronics leads in 7 countries (FR, GB, NL, ES, IT, KE, US); Home & Kitchen leads in 4 countries (DE, BE, IE, PT).

| country | leading_category | category_revenue | share_of_country_pct |
|---|---|---|---|
| FR | Electronics | 15,128.16 | 35.60 |
| DE | Home & Kitchen | 11,448.73 | 31.50 |
| GB | Electronics | 11,961.76 | 40.50 |
| NL | Electronics | 7,065.75 | 38.80 |
| BE | Home & Kitchen | 5,384.90 | 41.20 |
| ES | Electronics | 4,340.22 | 41.30 |
| IT | Electronics | 3,380.40 | 32.40 |
| KE | Electronics | 3,449.46 | 38.20 |
| IE | Home & Kitchen | 2,152.37 | 34.80 |
| PT | Home & Kitchen | 2,217.70 | 36.00 |
| US | Electronics | 2,236.55 | 45.80 |

SQL: `sql/business_questions.sql` · CSV: `reports/sample_outputs/q20_top_category_per_country.csv`

## a01_cumulative_revenue

**Cumulative revenue and 3-month moving average.** How does revenue accumulate through the year, and what does the 3-month moving average show?

**Finding:** Half of the year's revenue is only reached in 2025-08; the 3-month moving average climbs from €12,004.40 in 2025-03 to €24,350.24.

| order_month | net_revenue | cumulative_revenue | moving_avg_3m |
|---|---|---|---|
| 2025-01 | 13,932.82 | 13,932.82 | 13,932.82 |
| 2025-02 | 9,319.45 | 23,252.27 | 11,626.14 |
| 2025-03 | 12,760.94 | 36,013.21 | 12,004.40 |
| 2025-04 | 10,419.46 | 46,432.67 | 10,833.28 |
| 2025-05 | 11,853.84 | 58,286.51 | 11,678.08 |
| 2025-06 | 12,947.01 | 71,233.52 | 11,740.10 |
| 2025-07 | 18,287.42 | 89,520.94 | 14,362.76 |
| 2025-08 | 10,978.98 | 100,499.92 | 14,071.14 |
| 2025-09 | 13,306.13 | 113,806.05 | 14,190.84 |
| 2025-10 | 19,931.63 | 133,737.68 | 14,738.91 |
| 2025-11 | 31,029.12 | 164,766.80 | 21,422.29 |
| 2025-12 | 22,089.97 | 186,856.77 | 24,350.24 |

SQL: `sql/advanced_analysis.sql` · CSV: `reports/sample_outputs/a01_cumulative_revenue.csv`

## a02_month_over_month

**Month-over-month growth.** By how much does each month's revenue rise or fall compared with the previous month?

**Finding:** The largest monthly rise is 2025-11 (+55.7 %) and the largest fall is 2025-08 (-40.0 %).

| order_month | net_revenue | change_vs_previous | change_pct |
|---|---|---|---|
| 2025-01 | 13,932.82 | – | – |
| 2025-02 | 9,319.45 | -4,613.37 | -33.10 |
| 2025-03 | 12,760.94 | 3,441.49 | 36.90 |
| 2025-04 | 10,419.46 | -2,341.48 | -18.30 |
| 2025-05 | 11,853.84 | 1,434.38 | 13.80 |
| 2025-06 | 12,947.01 | 1,093.17 | 9.20 |
| 2025-07 | 18,287.42 | 5,340.41 | 41.20 |
| 2025-08 | 10,978.98 | -7,308.44 | -40.00 |
| 2025-09 | 13,306.13 | 2,327.15 | 21.20 |
| 2025-10 | 19,931.63 | 6,625.50 | 49.80 |
| 2025-11 | 31,029.12 | 11,097.49 | 55.70 |
| 2025-12 | 22,089.97 | -8,939.15 | -28.80 |

SQL: `sql/advanced_analysis.sql` · CSV: `reports/sample_outputs/a02_month_over_month.csv`

## a03_product_rank_in_category

**Product ranking within each category.** Which product leads each category, and how far ahead of the runner-up is it?

**Finding:** Stand Mixer dominates Home & Kitchen, earning €34,811.54 more than the next product in its category.

| category | product_name | rank_in_category | net_revenue | lead_over_next |
|---|---|---|---|---|
| Beauty & Personal Care | Hair Dryer Ionic | 1 | 6,293.70 | 3,145.06 |
| Beauty & Personal Care | Beard Trimmer | 2 | 3,148.64 | 580.99 |
| Books | Practical SQL Handbook | 1 | 3,361.53 | 651.13 |
| Books | Python for Analysts | 2 | 2,710.40 | 313.55 |
| Electronics | 4K Action Camera | 1 | 30,879.65 | 13,753.85 |
| Electronics | Noise-Cancelling Headphones | 2 | 17,125.80 | 9,349.15 |
| Home & Kitchen | Stand Mixer | 1 | 39,977.95 | 34,811.54 |
| Home & Kitchen | Chef's Knife 20cm | 2 | 5,166.41 | 2,102.51 |
| Sports & Outdoors | Adjustable Dumbbells | 1 | 17,690.40 | 10,937.25 |
| Sports & Outdoors | Trail Running Shoes | 2 | 6,753.15 | 4,639.05 |
| Toys & Games | Strategy Board Game | 1 | 3,455.03 | 623.63 |
| Toys & Games | Science Kit for Kids | 2 | 2,831.40 | 495.75 |

SQL: `sql/advanced_analysis.sql` · CSV: `reports/sample_outputs/a03_product_rank_in_category.csv`

## a04_customer_value_tiers

**Customer value tiers (quartiles).** If buying customers are split into four equal groups by lifetime value, how much revenue does each group contribute?

**Finding:** The top quarter of buying customers brings in 59.7 % of revenue; the bottom quarter 3.0 %.

| value_tier | customers | average_orders | net_revenue | revenue_share_pct |
|---|---|---|---|---|
| Q1 (top 25%) | 32 | 13.41 | 111,617.17 | 59.70 |
| Q2 | 32 | 5.72 | 46,831.33 | 25.10 |
| Q3 | 32 | 4.06 | 22,873.06 | 12.20 |
| Q4 (bottom 25%) | 32 | 2.13 | 5,535.21 | 3.00 |

SQL: `sql/advanced_analysis.sql` · CSV: `reports/sample_outputs/a04_customer_value_tiers.csv`

## a05_pareto_customers

**Revenue concentration (Pareto).** What share of buying customers generates 50 % and 80 % of revenue?

**Finding:** 18.8 % of buying customers generate half of the revenue and 44.5 % generate 80 %.

| target_pct | customers_needed | buying_customers | share_of_customers_pct |
|---|---|---|---|
| 50 | 24 | 128 | 18.80 |
| 80 | 57 | 128 | 44.50 |

SQL: `sql/advanced_analysis.sql` · CSV: `reports/sample_outputs/a05_pareto_customers.csv`
