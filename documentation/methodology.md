# Methodology

## 1. Data

All data is **synthetic**, produced by `scripts/generate_data.py` with a fixed seed (2025). The same seed
always produces byte-identical files (checked by comparing SHA-256 hashes across two runs).

| Entity | Rows | How it is generated |
|---|---|---|
| customers | 150 | random names from fixed lists, 11 countries with weights, sign-up 2023-01-01 to 2025-10-31; ~7 % without a city |
| products | 36 | 6 categories × 6 products with fixed list prices (€14.90–€349.00) |
| orders | 1,020 | dates across 2025 with a November/December peak; customers drawn with skewed frequency; status mix ≈ 80/6/9/5 % (completed/pending/cancelled/refunded); payment mix ≈ 55/25/12/8 % |
| order_items | 1,762 | 1–4 distinct products per order, quantities 1–6, about 43 % of lines discounted 5–20 % |

15 customers are deliberately excluded from ordering; 3 more, who signed up late, were never drawn —
18 customers without orders in total.

### Two datasets

- `data/raw/` — every row is valid, but about 12 % of values use a different *format*: alternate date
  formats, upper/lower case, extra spaces, `€` signs, decimal commas, `10%` discounts, status and payment
  aliases. This exercises the normalisation rules.
- `data/quality_test/` — the same rows plus **49 deliberately invalid rows** appended to the files,
  covering every row-level error code (missing values, bad formats, out-of-range values, duplicates,
  broken foreign keys, cascades, orders with no valid lines, a malformed row).

### Test oracle

The generator also writes, from the canonical values and in plain Python (independently of the
pipeline):

- `data/expected/clean_expected.json` — row counts and money totals (overall, per status, per category,
  per month).
- `data/expected/quality_test_manifest.csv` — for each injected row: file, row number, key, the exact
  error codes it must receive, and a reason.

The tests require that (a) the rejected rows of the quality run equal the manifest exactly — same rows,
same codes, nothing extra; (b) the valid records of the quality run are identical to those of the clean
run; and (c) every SQL total matches the oracle to the cent.

## 2. Extraction

Files must be UTF-8 (a BOM is accepted). Header names are normalised. A missing file, wrong encoding,
missing required column or duplicate column is a **file-level** failure: the run is recorded as failed
and nothing is loaded. Empty or header-only files are allowed (zero records, warning). Rows with the
wrong number of values are kept and rejected individually.

## 3. Transformation rules

| Rule | Detail |
|---|---|
| Whitespace | trimmed and collapsed; empty text = missing |
| IDs | upper-cased, then checked against `C####`, `P###`, `O#####` |
| Names | all-lower or all-upper names are title-cased; mixed case is kept as written |
| Emails | lower-cased, then checked with a strict pattern |
| Dates | ISO first; slashed and dashed dates are read **day-first** (`04/03/2025` = 4 March), as in the European source systems |
| Money | currency symbols and spaces removed; the right-most `,` or `.` is the decimal mark; stored in cents |
| Discounts | `%` values divided by 100; plain numbers above 1 are rejected as ambiguous; stored in basis points; empty = 0 (a documented default, counted as "optional value defaulted") |
| Choices | status, payment method and category matched case-insensitively against the allowed list and its aliases |

## 4. Validation

All field rules run on every row, and *all* issues are collected (a row can carry several codes). Then,
in order: duplicates within each file → unique email and product name → orders' customer must be valid
and order date ≥ sign-up → lines' order and product must be valid → an order must keep at least one valid
line. A rejected parent therefore cascades to its children, with a message saying the parent "was
rejected" rather than "does not exist". The first occurrence of a duplicated key wins.

Rejected rows are never silently dropped: each is written to `rejected_records` and to
`data/rejected/<entity>_rejected.csv` with its original values, codes and messages.

## 5. Loading

One transaction per run. **Upsert** (default) inserts new keys, updates changed rows and counts
identical rows as unchanged; records missing from the source are left in place. **Replace** clears the
four business tables first. Any database error rolls back the entire load. `PRAGMA foreign_keys = ON`
is set on every connection.

## 6. Analysis rules

- **Recognised revenue = net amount of completed orders.** Net = gross − line discount. Pending,
  cancelled and refunded orders are reported separately (status breakdown, lost value) and are never
  included in revenue.
- Average order value = net revenue / number of completed orders.
- Discounts are rounded half-up to the cent per line.
- "Buying customer" = a customer with at least one completed order.
- Amounts are reported in EUR (the synthetic data uses a single currency).
- Insight sentences in the reports are generated from the query results at run time.

## 7. Limitations

- The data is synthetic; patterns (seasonality, product popularity, customer frequency) come from the
  generator's parameters, so the findings demonstrate the method, not real market behaviour.
- Orders cover 2025 only while sign-ups go back to 2023, which inflates "time to first order".
- The weighted customer selection makes repeat buying very common (about 90 % of buyers).
- Upsert does not delete records that disappear from a later source file; use `--mode replace` for a
  full refresh.
- SQLite is single-writer; the design targets batch loads, not concurrent writes.
