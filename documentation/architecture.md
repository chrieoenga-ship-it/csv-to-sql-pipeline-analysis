# Architecture

## Overview

The pipeline turns four retail CSV exports into a validated SQLite database, then answers business
questions with SQL and writes reports and charts. It runs from one command-line entry point and needs
only Python 3.10+ and matplotlib (for charts).

```mermaid
flowchart LR
    A[data/raw/*.csv<br>or data/quality_test/*.csv] --> B[Extract<br>src/extract.py]
    B -->|file errors stop the run| X[(etl_runs: failed)]
    B --> C[Validate + transform<br>src/validate.py<br>src/transform.py]
    C -->|valid records| D[Load, one transaction<br>src/load.py]
    C -->|rejected rows + codes| R[data/rejected/*.csv<br>rejected_records table]
    D --> DB[(database/retail.db)]
    DB --> E[SQL analysis<br>sql/*.sql via src/analysis.py]
    E --> F[Reports + charts<br>src/reporting.py]
    F --> G[reports/]
```

## Components

| Module | Responsibility |
|---|---|
| `src/config.py` | Loads `config/settings.json` (+ `ETL_*` environment overrides) and defines the four source-file specifications in foreign-key order. |
| `src/extract.py` | Reads each CSV as UTF-8 (BOM allowed), normalises header names, checks required columns, flags malformed rows. File-level problems raise `ExtractError` and stop the run before anything is loaded. |
| `src/transform.py` | Pure functions that turn raw text into canonical values (dates, money in cents, quantities, discounts in basis points, IDs, names, emails, statuses, payment methods, categories, countries). Each raises `FieldError` with a stable code. |
| `src/validate.py` | Applies the field rules to every record, then the cross-record rules: duplicates, unique email/product name, foreign keys with cascade, order date vs sign-up date, orders with no valid lines. Collects *all* issues per row. |
| `src/load.py` | Creates the schema and loads the valid records inside one transaction (upsert or replace). Any SQLite error rolls the whole load back. All values are bound parameters. |
| `src/pipeline.py` | Orchestrates a run: records it in `etl_runs`, writes rejected rows to the database and to `data/rejected/`, writes the cleaned records to `data/processed/`. |
| `src/analysis.py` | Parses the named query blocks in `sql/business_questions.sql` and `sql/advanced_analysis.sql` and executes them. |
| `src/reporting.py` | Generates insight sentences from query results, Markdown/JSON/CSV reports, the data-quality report and the charts. |
| `src/main.py` | CLI: `init-db`, `etl`, `validate`, `analyze`, `report`, `test`. |
| `src/logging_setup.py` | Console logging plus a rotating `logs/etl.log`. |
| `scripts/generate_data.py` | Seeded synthetic data generator and test oracle. |

## Database

![ER diagram](er_diagram.png)

```mermaid
erDiagram
    customers ||--o{ orders : places
    orders ||--|{ order_items : contains
    products ||--o{ order_items : "sold in"
    etl_runs ||--o{ rejected_records : logs
    customers {
        TEXT customer_id PK
        TEXT email UK
        TEXT country
        TEXT signup_date
    }
    orders {
        TEXT order_id PK
        TEXT customer_id FK
        TEXT order_date
        TEXT status
        TEXT payment_method
    }
    order_items {
        TEXT order_id PK,FK
        INTEGER line_number PK
        TEXT product_id FK
        INTEGER quantity
        INTEGER unit_price_cents
        INTEGER discount_bp
    }
    products {
        TEXT product_id PK
        TEXT product_name UK
        TEXT category
        INTEGER unit_price_cents
    }
```

Design choices:

- **Money as integer cents, discounts as integer basis points.** Sums are exact; no floating-point
  drift. Views convert to currency only for output.
- **Constraints in the database as well as in Python.** PRIMARY KEY, FOREIGN KEY, UNIQUE and CHECK
  constraints (ID formats, ISO dates, positive prices, quantity 1–100, discount 0–50 %, allowed statuses
  and payment methods) mean bad data cannot enter even if the Python validation were bypassed. The test
  suite checks that the constraints fire.
- **Views hold the business logic once.** `v_order_lines` computes gross, discount and net per line;
  `v_order_totals` aggregates per order; `v_sales` keeps completed orders only. Every query uses them, so
  the revenue rule is defined in one place.
- **Indexes** on the foreign keys and on `order_date`, `status` and `category`, which the analysis
  filters and groups by.
- **Run tracking.** `etl_runs` stores each run's status, duration and full statistics as JSON;
  `rejected_records` keeps every rejected row with its codes and original values.

## Run lifecycle

1. Insert an `etl_runs` row with status `running`.
2. Extract all four files. A file-level error marks the run `failed` and stops; the database is unchanged.
3. Validate and transform every row; build per-entity statistics.
4. Load valid records in one transaction (`BEGIN … COMMIT`, `ROLLBACK` on error).
5. Store rejected rows; write `data/rejected/<entity>_rejected.csv` and `data/processed/<table>_clean.csv`.
6. Update the run to `success` (or `failed`) with duration and statistics.

Re-running the same files is a no-op in upsert mode (0 inserted, 0 updated), which the tests verify.

## Security and privacy

- All SQL that uses data values is parameterised. Table and column names come from a fixed mapping in
  `src/load.py`, never from input.
- No credentials, API keys or network access are used.
- Reports show paths relative to the project (`data/raw`, `database/retail.db`) so no local folder names
  are published.
- The database, logs and caches are excluded from Git (`.gitignore`).
- All data is synthetic; emails use the reserved `example.com/.org/.net` domains.
