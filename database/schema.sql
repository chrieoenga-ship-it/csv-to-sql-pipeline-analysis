-- CSV-to-SQL pipeline: SQLite schema
-- Applied by `python -m src.main init-db` (and automatically by the ETL). Safe to re-run.
-- Money is stored as INTEGER cents and discounts as INTEGER basis points (1 bp = 0.01 %),
-- so sums are exact. Views convert back to currency units.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS customers (
    customer_id   TEXT PRIMARY KEY CHECK (customer_id GLOB 'C[0-9][0-9][0-9][0-9]'),
    first_name    TEXT NOT NULL CHECK (length(first_name) > 0),
    last_name     TEXT NOT NULL CHECK (length(last_name) > 0),
    email         TEXT NOT NULL UNIQUE CHECK (email LIKE '%_@_%._%'),
    city          TEXT,
    country       TEXT NOT NULL CHECK (length(country) = 2 AND country = upper(country)),
    signup_date   TEXT NOT NULL CHECK (date(signup_date) IS signup_date)
);

CREATE TABLE IF NOT EXISTS products (
    product_id        TEXT PRIMARY KEY CHECK (product_id GLOB 'P[0-9][0-9][0-9]'),
    product_name      TEXT NOT NULL UNIQUE,
    category          TEXT NOT NULL,
    unit_price_cents  INTEGER NOT NULL CHECK (unit_price_cents > 0)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id        TEXT PRIMARY KEY CHECK (order_id GLOB 'O[0-9][0-9][0-9][0-9][0-9]'),
    customer_id     TEXT NOT NULL REFERENCES customers(customer_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    order_date      TEXT NOT NULL CHECK (date(order_date) IS order_date),
    status          TEXT NOT NULL CHECK (status IN ('completed', 'pending', 'cancelled', 'refunded')),
    payment_method  TEXT NOT NULL CHECK (payment_method IN ('card', 'paypal', 'bank_transfer', 'cash_on_delivery'))
);

CREATE TABLE IF NOT EXISTS order_items (
    order_id          TEXT NOT NULL REFERENCES orders(order_id) ON UPDATE CASCADE ON DELETE CASCADE,
    line_number       INTEGER NOT NULL CHECK (line_number >= 1),
    product_id        TEXT NOT NULL REFERENCES products(product_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    quantity          INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 100),
    unit_price_cents  INTEGER NOT NULL CHECK (unit_price_cents > 0),
    discount_bp       INTEGER NOT NULL DEFAULT 0 CHECK (discount_bp BETWEEN 0 AND 5000),
    PRIMARY KEY (order_id, line_number)
);

-- Pipeline bookkeeping
CREATE TABLE IF NOT EXISTS etl_runs (
    run_id        TEXT PRIMARY KEY,
    started_at    TEXT NOT NULL,
    finished_at   TEXT,
    source_dir    TEXT NOT NULL,
    mode          TEXT NOT NULL CHECK (mode IN ('upsert', 'replace')),
    status        TEXT NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    duration_s    REAL,
    stats_json    TEXT,
    error         TEXT
);

CREATE TABLE IF NOT EXISTS rejected_records (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT NOT NULL REFERENCES etl_runs(run_id) ON DELETE CASCADE,
    entity       TEXT NOT NULL,
    source_file  TEXT NOT NULL,
    row_number   INTEGER NOT NULL,
    record_key   TEXT,
    error_codes  TEXT NOT NULL,
    messages     TEXT NOT NULL,
    raw_record   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_items_product ON order_items(product_id);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_rejected_run ON rejected_records(run_id, entity);

-- One row per order line with gross, discount and net amounts (cents).
-- Discount is rounded half-up to the cent: (gross * bp + 5000) / 10000.
CREATE VIEW IF NOT EXISTS v_order_lines AS
SELECT
    oi.order_id,
    oi.line_number,
    o.customer_id,
    o.order_date,
    substr(o.order_date, 1, 7)                                   AS order_month,
    o.status,
    o.payment_method,
    oi.product_id,
    p.product_name,
    p.category,
    oi.quantity,
    oi.unit_price_cents,
    oi.discount_bp,
    oi.quantity * oi.unit_price_cents                            AS gross_cents,
    (oi.quantity * oi.unit_price_cents * oi.discount_bp + 5000) / 10000 AS discount_cents,
    oi.quantity * oi.unit_price_cents
      - (oi.quantity * oi.unit_price_cents * oi.discount_bp + 5000) / 10000 AS net_cents
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id;

-- One row per order with its totals.
CREATE VIEW IF NOT EXISTS v_order_totals AS
SELECT
    order_id, customer_id, order_date, order_month, status, payment_method,
    COUNT(*)            AS line_count,
    SUM(quantity)       AS units,
    SUM(gross_cents)    AS gross_cents,
    SUM(discount_cents) AS discount_cents,
    SUM(net_cents)      AS net_cents
FROM v_order_lines
GROUP BY order_id;

-- Recognised sales: completed orders only (see documentation/methodology.md).
CREATE VIEW IF NOT EXISTS v_sales AS
SELECT * FROM v_order_lines WHERE status = 'completed';
