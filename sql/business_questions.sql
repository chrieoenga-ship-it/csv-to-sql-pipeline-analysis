-- Business questions answered from the loaded database.
-- Run all of them with:  python -m src.main analyze
--
-- Each block starts with "-- name:", "-- title:" and "-- question:" lines; src/analysis.py
-- splits the file on those markers, runs every query and saves the results.
--
-- Revenue rule: recognised revenue = NET amount (after line discounts) of COMPLETED orders.
-- Pending, cancelled and refunded orders are reported separately and never counted as revenue.
-- Amounts are stored in cents; queries return currency units (EUR) rounded to 2 decimals.

-- name: q01_revenue_summary
-- title: Recognised revenue summary
-- question: How much revenue did completed orders generate, before and after discounts, and what is the average order value?
SELECT
    COUNT(DISTINCT order_id)                                   AS completed_orders,
    SUM(quantity)                                              AS units_sold,
    ROUND(SUM(gross_cents) / 100.0, 2)                         AS gross_revenue,
    ROUND(SUM(discount_cents) / 100.0, 2)                      AS discounts_given,
    ROUND(SUM(net_cents) / 100.0, 2)                           AS net_revenue,
    ROUND(SUM(net_cents) / 100.0 / COUNT(DISTINCT order_id), 2) AS average_order_value
FROM v_sales;

-- name: q02_monthly_revenue
-- title: Monthly revenue trend
-- question: How do completed orders and net revenue develop month by month?
SELECT
    order_month,
    COUNT(*)                            AS completed_orders,
    ROUND(SUM(net_cents) / 100.0, 2)    AS net_revenue,
    ROUND(AVG(net_cents) / 100.0, 2)    AS average_order_value
FROM v_order_totals
WHERE status = 'completed'
GROUP BY order_month
ORDER BY order_month;

-- name: q03_revenue_by_category
-- title: Revenue by product category
-- question: Which categories generate the most net revenue, and what share of the total does each represent?
SELECT
    category,
    SUM(quantity)                                                        AS units_sold,
    ROUND(SUM(net_cents) / 100.0, 2)                                     AS net_revenue,
    ROUND(100.0 * SUM(net_cents) / (SELECT SUM(net_cents) FROM v_sales), 1) AS revenue_share_pct
FROM v_sales
GROUP BY category
ORDER BY net_revenue DESC;

-- name: q04_top_products_revenue
-- title: Top 10 products by revenue
-- question: Which ten products bring in the most net revenue?
SELECT
    product_id,
    product_name,
    category,
    SUM(quantity)                       AS units_sold,
    ROUND(SUM(net_cents) / 100.0, 2)    AS net_revenue
FROM v_sales
GROUP BY product_id
ORDER BY SUM(net_cents) DESC, product_id
LIMIT 10;

-- name: q05_top_products_units
-- title: Top 10 products by units sold
-- question: Which ten products sell the most units, regardless of price?
SELECT
    product_id,
    product_name,
    category,
    SUM(quantity)                       AS units_sold,
    COUNT(DISTINCT order_id)            AS orders
FROM v_sales
GROUP BY product_id
ORDER BY units_sold DESC, product_id
LIMIT 10;

-- name: q06_top_customers
-- title: Top 10 customers by lifetime value
-- question: Who are the ten most valuable customers, and how often do they order?
SELECT
    c.customer_id,
    c.first_name || ' ' || c.last_name          AS customer,
    c.country,
    COUNT(*)                                    AS completed_orders,
    ROUND(SUM(t.net_cents) / 100.0, 2)          AS lifetime_value,
    MAX(t.order_date)                           AS last_order
FROM v_order_totals t
JOIN customers c ON c.customer_id = t.customer_id
WHERE t.status = 'completed'
GROUP BY c.customer_id
ORDER BY SUM(t.net_cents) DESC, c.customer_id
LIMIT 10;

-- name: q07_revenue_by_country
-- title: Revenue by country
-- question: How are customers, completed orders and revenue spread across countries?
SELECT
    c.country,
    COUNT(DISTINCT c.customer_id)               AS buying_customers,
    COUNT(*)                                    AS completed_orders,
    ROUND(SUM(t.net_cents) / 100.0, 2)          AS net_revenue,
    ROUND(SUM(t.net_cents) / 100.0 / COUNT(*), 2) AS average_order_value
FROM v_order_totals t
JOIN customers c ON c.customer_id = t.customer_id
WHERE t.status = 'completed'
GROUP BY c.country
ORDER BY SUM(t.net_cents) DESC;

-- name: q08_payment_methods
-- title: Payment methods
-- question: How do customers pay, and does the average order value differ by payment method?
SELECT
    payment_method,
    COUNT(*)                                                         AS orders,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM orders), 1)       AS share_of_all_orders_pct,
    SUM(status = 'completed')                                        AS completed_orders,
    ROUND(AVG(CASE WHEN status = 'completed' THEN net_cents END) / 100.0, 2) AS completed_aov
FROM v_order_totals
GROUP BY payment_method
ORDER BY orders DESC;

-- name: q09_order_status
-- title: Order status breakdown
-- question: How many orders end up completed, pending, cancelled or refunded, and how much order value sits in each status?
SELECT
    status,
    COUNT(*)                                                    AS orders,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM orders), 1)  AS share_pct,
    ROUND(SUM(net_cents) / 100.0, 2)                            AS order_value
FROM v_order_totals
GROUP BY status
ORDER BY orders DESC;

-- name: q10_lost_value_by_category
-- title: Cancellations and refunds by category
-- question: Which categories lose the most value to cancelled and refunded orders?
SELECT
    category,
    ROUND(SUM(CASE WHEN status IN ('cancelled', 'refunded') THEN net_cents ELSE 0 END) / 100.0, 2) AS lost_value,
    ROUND(SUM(net_cents) / 100.0, 2)                                                              AS all_order_value,
    ROUND(100.0 * SUM(CASE WHEN status IN ('cancelled', 'refunded') THEN net_cents ELSE 0 END)
          / SUM(net_cents), 1)                                                                    AS lost_share_pct
FROM v_order_lines
GROUP BY category
ORDER BY lost_share_pct DESC;

-- name: q11_customers_without_orders
-- title: Customers who never ordered
-- question: Which registered customers have not placed any order at all?
SELECT
    c.customer_id,
    c.first_name || ' ' || c.last_name AS customer,
    c.country,
    c.signup_date
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.signup_date;

-- name: q12_repeat_customers
-- title: Repeat versus one-time buyers
-- question: How many buying customers came back for a second completed order, and how much revenue do they account for?
WITH per_customer AS (
    SELECT customer_id, COUNT(*) AS orders, SUM(net_cents) AS net_cents
    FROM v_order_totals
    WHERE status = 'completed'
    GROUP BY customer_id
)
SELECT
    CASE WHEN orders = 1 THEN 'one-time' ELSE 'repeat' END        AS segment,
    COUNT(*)                                                     AS customers,
    SUM(orders)                                                  AS completed_orders,
    ROUND(SUM(net_cents) / 100.0, 2)                             AS net_revenue,
    ROUND(100.0 * SUM(net_cents) / (SELECT SUM(net_cents) FROM per_customer), 1) AS revenue_share_pct
FROM per_customer
GROUP BY segment
ORDER BY segment;

-- name: q13_discount_impact
-- title: Discount levels
-- question: How often are discounts used, how large are they, and what do they cost?
SELECT
    printf('%d%%', discount_bp / 100)       AS discount,
    COUNT(*)                                AS order_lines,
    SUM(quantity)                           AS units,
    ROUND(SUM(gross_cents) / 100.0, 2)      AS gross_revenue,
    ROUND(SUM(discount_cents) / 100.0, 2)   AS discount_cost,
    ROUND(SUM(net_cents) / 100.0, 2)        AS net_revenue
FROM v_sales
GROUP BY discount_bp
ORDER BY discount_bp;

-- name: q14_weekday_pattern
-- title: Orders by day of the week
-- question: On which days of the week do customers place the most completed orders?
SELECT
    CAST(strftime('%w', order_date) AS INTEGER)                  AS weekday_number,
    CASE strftime('%w', order_date)
        WHEN '0' THEN 'Sunday' WHEN '1' THEN 'Monday' WHEN '2' THEN 'Tuesday'
        WHEN '3' THEN 'Wednesday' WHEN '4' THEN 'Thursday' WHEN '5' THEN 'Friday'
        ELSE 'Saturday' END                                      AS weekday,
    COUNT(*)                                                     AS completed_orders,
    ROUND(SUM(net_cents) / 100.0, 2)                             AS net_revenue
FROM v_order_totals
WHERE status = 'completed'
GROUP BY weekday_number
ORDER BY CASE WHEN weekday_number = 0 THEN 7 ELSE weekday_number END;

-- name: q15_quarterly_growth
-- title: Quarterly revenue and growth
-- question: How does net revenue change from one quarter to the next?
WITH q AS (
    SELECT substr(order_date, 1, 4) || '-Q' || ((CAST(substr(order_date, 6, 2) AS INTEGER) + 2) / 3) AS quarter,
           SUM(net_cents) AS net_cents, COUNT(DISTINCT order_id) AS orders
    FROM v_sales
    GROUP BY quarter
)
SELECT
    quarter,
    orders                                                                     AS completed_orders,
    ROUND(net_cents / 100.0, 2)                                                AS net_revenue,
    ROUND(100.0 * (net_cents - LAG(net_cents) OVER (ORDER BY quarter))
          / LAG(net_cents) OVER (ORDER BY quarter), 1)                         AS growth_vs_previous_pct
FROM q
ORDER BY quarter;

-- name: q16_signup_cohorts
-- title: Sign-up cohorts and conversion
-- question: How many customers signed up each year, and what share of them has placed at least one completed order?
SELECT
    substr(c.signup_date, 1, 4)                                              AS signup_year,
    COUNT(*)                                                                 AS customers,
    SUM(EXISTS (SELECT 1 FROM orders o
                WHERE o.customer_id = c.customer_id AND o.status = 'completed')) AS converted,
    ROUND(100.0 * SUM(EXISTS (SELECT 1 FROM orders o
                WHERE o.customer_id = c.customer_id AND o.status = 'completed')) / COUNT(*), 1) AS conversion_pct
FROM customers c
GROUP BY signup_year
ORDER BY signup_year;

-- name: q17_time_to_first_order
-- title: Time from sign-up to first order
-- question: How long do customers take between signing up and placing their first order (any status, within the 2025 order data)?
WITH firsts AS (
    SELECT c.customer_id,
           julianday(MIN(o.order_date)) - julianday(c.signup_date) AS days
    FROM customers c
    JOIN orders o ON o.customer_id = c.customer_id
    GROUP BY c.customer_id
),
ranked AS (
    SELECT days, ROW_NUMBER() OVER (ORDER BY days) AS rn, COUNT(*) OVER () AS n FROM firsts
)
SELECT
    COUNT(*)                                                         AS customers_with_orders,
    CAST(MIN(days) AS INTEGER)                                       AS min_days,
    ROUND(AVG(days), 1)                                              AS average_days,
    (SELECT CAST(AVG(days) AS INTEGER) FROM ranked
      WHERE rn IN ((n + 1) / 2, (n + 2) / 2))                        AS median_days,
    CAST(MAX(days) AS INTEGER)                                       AS max_days,
    SUM(days <= 30)                                                  AS within_30_days
FROM firsts;

-- name: q18_slow_movers
-- title: Slowest-selling products
-- question: Which five products sell the fewest units in completed orders (candidates for review)?
SELECT
    p.product_id,
    p.product_name,
    p.category,
    ROUND(p.unit_price_cents / 100.0, 2)            AS list_price,
    COALESCE(SUM(s.quantity), 0)                    AS units_sold,
    ROUND(COALESCE(SUM(s.net_cents), 0) / 100.0, 2) AS net_revenue
FROM products p
LEFT JOIN v_sales s ON s.product_id = p.product_id
GROUP BY p.product_id
ORDER BY units_sold, net_revenue, p.product_id
LIMIT 5;

-- name: q19_basket_size
-- title: Basket size
-- question: How many distinct products and units does a completed order contain on average, and how is that distributed?
SELECT
    line_count                                                         AS products_in_order,
    COUNT(*)                                                           AS completed_orders,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                 AS share_pct,
    ROUND(AVG(units), 2)                                               AS average_units,
    ROUND(AVG(net_cents) / 100.0, 2)                                   AS average_order_value
FROM v_order_totals
WHERE status = 'completed'
GROUP BY line_count
ORDER BY line_count;

-- name: q20_top_category_per_country
-- title: Leading category in each country
-- question: Which category earns the most revenue in each country?
WITH cc AS (
    SELECT c.country, s.category, SUM(s.net_cents) AS net_cents
    FROM v_sales s
    JOIN customers c ON c.customer_id = s.customer_id
    GROUP BY c.country, s.category
),
ranked AS (
    SELECT country, category, net_cents,
           RANK() OVER (PARTITION BY country ORDER BY net_cents DESC) AS rnk,
           SUM(net_cents) OVER (PARTITION BY country)                AS country_cents
    FROM cc
)
SELECT
    country,
    category                                         AS leading_category,
    ROUND(net_cents / 100.0, 2)                      AS category_revenue,
    ROUND(100.0 * net_cents / country_cents, 1)      AS share_of_country_pct
FROM ranked
WHERE rnk = 1
ORDER BY country_cents DESC;
