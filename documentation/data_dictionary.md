# Data dictionary

## Source files (`data/raw/`, `data/quality_test/`)

Header names are case- and spacing-insensitive (`Customer ID` → `customer_id`). Columns marked
*optional* may be absent or empty.

### customers.csv

| Column | Required | Accepted input | Stored as |
|---|---|---|---|
| customer_id | yes | `C` + 4 digits, any case | `C0001` |
| first_name | yes | text; extra spaces trimmed; all-lower/all-upper title-cased | `Ada` |
| last_name | yes | as first_name | `Lovelace` |
| email | yes | valid address, any case; must be unique | lower case |
| city | optional | text | text or NULL |
| country | yes | ISO 3166 alpha-2 of a served market (BE DE ES FR GB IE IT KE NL PT US) | upper case |
| signup_date | yes | `YYYY-MM-DD`, `DD/MM/YYYY`, `YYYY/MM/DD`, `DD-MM-YYYY`, `DD Mon YYYY`, `DD Month YYYY`; not before 2023-01-01, not in the future | ISO date |

### products.csv

| Column | Required | Accepted input | Stored as |
|---|---|---|---|
| product_id | yes | `P` + 3 digits | `P001` |
| product_name | yes | text; must be unique | text |
| category | yes | one of the 6 configured categories, any case, `and` or `&` | canonical name |
| unit_price | yes | 0.01–5000.00, max 2 decimals; `€`, spaces, decimal comma and thousands separators accepted | `unit_price_cents` INTEGER |

### orders.csv

| Column | Required | Accepted input | Stored as |
|---|---|---|---|
| order_id | yes | `O` + 5 digits | `O00001` |
| customer_id | yes | must reference a valid customer | text |
| order_date | yes | date formats as above; not before the customer's sign-up date | ISO date |
| status | yes | completed, pending, cancelled, refunded (+ aliases: complete, canceled, refund) | lower case |
| payment_method | yes | card, paypal, bank_transfer, cash_on_delivery (+ aliases: credit/debit card, pay pal, bank transfer, transfer, cod) | canonical code |

### order_items.csv

| Column | Required | Accepted input | Stored as |
|---|---|---|---|
| order_id | yes | must reference a valid order | text |
| line_number | yes | whole number ≥ 1; (order_id, line_number) unique | INTEGER |
| product_id | yes | must reference a valid product | text |
| quantity | yes | whole number 1–100 | INTEGER |
| unit_price | yes | as product price — the price actually charged on this line | `unit_price_cents` INTEGER |
| discount_rate | optional | `0.10`, `0,10`, `10%`; 0–50 %; empty = no discount | `discount_bp` INTEGER (1000 = 10 %) |

## Database tables

| Table | Rows (clean data) | Key | Notes |
|---|---|---|---|
| customers | 150 | customer_id | email UNIQUE |
| products | 36 | product_id | product_name UNIQUE |
| orders | 1,020 | order_id | FK customer_id |
| order_items | 1,762 | (order_id, line_number) | FK order_id, product_id |
| etl_runs | 1 per run | run_id | status, duration, statistics JSON |
| rejected_records | 1 per rejected row per run | id | FK run_id |

## Views

| View | Grain | Columns added |
|---|---|---|
| v_order_lines | order line | order_month, status, payment_method, product_name, category, `gross_cents`, `discount_cents`, `net_cents` |
| v_order_totals | order | line_count, units, gross/discount/net cents |
| v_sales | order line, completed orders only | same as v_order_lines |

Formulas: `gross = quantity × unit_price_cents`; `discount = (gross × discount_bp + 5000) / 10000`
(integer division, i.e. rounded half-up to the cent); `net = gross − discount`.

## Error codes

| Code | Level | Meaning |
|---|---|---|
| E_FILE_NOT_FOUND | file | source file missing — run fails, nothing loaded |
| E_ENCODING | file | file is not UTF-8 — run fails |
| E_MISSING_COLUMNS | file | a required column is missing — run fails |
| E_DUPLICATE_COLUMNS | file | two headers normalise to the same name — run fails |
| E_MALFORMED_CSV / E_FILE_TOO_LARGE | file | unparseable file / over 50 MB — run fails |
| E_MALFORMED_ROW | row | too many or too few values |
| E_MISSING_VALUE | row | required value empty |
| E_INVALID_ID | row | ID does not match its format |
| E_INVALID_EMAIL | row | not a valid email address |
| E_INVALID_DATE | row | not a date in an accepted format |
| E_FUTURE_DATE | row | date after the run date |
| E_DATE_OUT_OF_RANGE | row | date before 2023-01-01 |
| E_INVALID_NUMBER | row | value is not a number |
| E_INVALID_PRICE | row | price ≤ 0, above 5000 or more than 2 decimals |
| E_INVALID_QUANTITY | row | quantity not a whole number in 1–100 |
| E_INVALID_DISCOUNT | row | discount outside 0–50 %, ambiguous (`1.5`) or finer than 0.01 % |
| E_INVALID_CATEGORY / STATUS / PAYMENT_METHOD / COUNTRY | row | value not in the allowed list |
| E_DUPLICATE_RECORD | cross-row | identical (after normalisation) to an earlier row |
| E_DUPLICATE_KEY | cross-row | key already used by an earlier row with different values |
| E_DUPLICATE_EMAIL / E_DUPLICATE_NAME | cross-row | email / product name already used |
| E_FK_CUSTOMER / E_FK_ORDER / E_FK_PRODUCT | cross-table | parent missing or rejected (cascade) |
| E_ORDER_BEFORE_SIGNUP | cross-table | order dated before the customer's sign-up |
| E_ORDER_NO_ITEMS | cross-table | order has no valid lines |
