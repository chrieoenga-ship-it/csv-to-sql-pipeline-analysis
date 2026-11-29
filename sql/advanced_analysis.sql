-- Advanced analysis with window functions (SQLite 3.25+).
-- Same block format and revenue rule as business_questions.sql.

-- name: a01_cumulative_revenue
-- title: Cumulative revenue and 3-month moving average
-- question: How does revenue accumulate through the year, and what does the 3-month moving average show?
WITH m AS (
    SELECT order_month, SUM(net_cents) AS net_cents FROM v_sales GROUP BY order_month
)
SELECT
    order_month,
    ROUND(net_cents / 100.0, 2)                                                        AS net_revenue,
    ROUND(SUM(net_cents) OVER (ORDER BY order_month) / 100.0, 2)                       AS cumulative_revenue,
    ROUND(AVG(net_cents) OVER (ORDER BY order_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) / 100.0, 2)
                                                                                       AS moving_avg_3m
FROM m
ORDER BY order_month;

-- name: a02_month_over_month
-- title: Month-over-month growth
-- question: By how much does each month's revenue rise or fall compared with the previous month?
WITH m AS (
    SELECT order_month, SUM(net_cents) AS net_cents FROM v_sales GROUP BY order_month
)
SELECT
    order_month,
    ROUND(net_cents / 100.0, 2)                                                   AS net_revenue,
    ROUND((net_cents - LAG(net_cents) OVER w) / 100.0, 2)                         AS change_vs_previous,
    ROUND(100.0 * (net_cents - LAG(net_cents) OVER w) / LAG(net_cents) OVER w, 1) AS change_pct
FROM m
WINDOW w AS (ORDER BY order_month)
ORDER BY order_month;

-- name: a03_product_rank_in_category
-- title: Product ranking within each category
-- question: Which product leads each category, and how far ahead of the runner-up is it?
WITH p AS (
    SELECT category, product_name, SUM(net_cents) AS net_cents FROM v_sales GROUP BY product_id
),
r AS (
    SELECT category, product_name, net_cents,
           RANK() OVER (PARTITION BY category ORDER BY net_cents DESC)       AS rank_in_category,
           LEAD(net_cents) OVER (PARTITION BY category ORDER BY net_cents DESC) AS next_cents
    FROM p
)
SELECT category, product_name, rank_in_category,
       ROUND(net_cents / 100.0, 2)                    AS net_revenue,
       ROUND((net_cents - next_cents) / 100.0, 2)     AS lead_over_next
FROM r
WHERE rank_in_category <= 2
ORDER BY category, rank_in_category;

-- name: a04_customer_value_tiers
-- title: Customer value tiers (quartiles)
-- question: If buying customers are split into four equal groups by lifetime value, how much revenue does each group contribute?
WITH c AS (
    SELECT customer_id, SUM(net_cents) AS net_cents, COUNT(*) AS orders
    FROM v_order_totals WHERE status = 'completed' GROUP BY customer_id
),
t AS (
    SELECT *, NTILE(4) OVER (ORDER BY net_cents DESC) AS tier FROM c
)
SELECT
    CASE tier WHEN 1 THEN 'Q1 (top 25%)' WHEN 2 THEN 'Q2' WHEN 3 THEN 'Q3' ELSE 'Q4 (bottom 25%)' END AS value_tier,
    COUNT(*)                                                            AS customers,
    ROUND(AVG(orders), 2)                                               AS average_orders,
    ROUND(SUM(net_cents) / 100.0, 2)                                    AS net_revenue,
    ROUND(100.0 * SUM(net_cents) / (SELECT SUM(net_cents) FROM c), 1)   AS revenue_share_pct
FROM t
GROUP BY tier
ORDER BY tier;

-- name: a05_pareto_customers
-- title: Revenue concentration (Pareto)
-- question: What share of buying customers generates 50 % and 80 % of revenue?
WITH c AS (
    SELECT customer_id, SUM(net_cents) AS net_cents
    FROM v_order_totals WHERE status = 'completed' GROUP BY customer_id
),
cum AS (
    SELECT net_cents,
           ROW_NUMBER() OVER (ORDER BY net_cents DESC, customer_id)                AS rn,
           COUNT(*) OVER ()                                                         AS n,
           SUM(net_cents) OVER (ORDER BY net_cents DESC, customer_id) * 1.0
             / SUM(net_cents) OVER ()                                               AS cum_share
    FROM c
)
SELECT
    target_pct,
    MIN(rn)                                AS customers_needed,
    MAX(n)                                 AS buying_customers,
    ROUND(100.0 * MIN(rn) / MAX(n), 1)     AS share_of_customers_pct
FROM cum
JOIN (SELECT 50 AS target_pct UNION ALL SELECT 80) t ON cum.cum_share >= t.target_pct / 100.0
GROUP BY target_pct
ORDER BY target_pct;
