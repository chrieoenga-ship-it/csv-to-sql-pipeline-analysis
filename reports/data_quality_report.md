# Data quality report

ETL run `20261129T085128Z-d9f05e` · source `data/quality_test` · mode `upsert` · status **success** · 0.105 s

## Records per file

| File | Source rows | Valid | Rejected | Duplicates | Missing required values | Optional values defaulted | Values normalised |
|---|---|---|---|---|---|---|---|
| customers.csv | 161 | 150 | 11 | 3 | 2 | 11 | 93 |
| products.csv | 43 | 36 | 7 | 1 | 0 | 0 | 8 |
| orders.csv | 1031 | 1020 | 11 | 1 | 1 | 0 | 376 |
| order_items.csv | 1782 | 1762 | 20 | 2 | 1 | 531 | 525 |
| **Total** | **3017** | **2968** | **49** | | | | |

## Load result

| Table | Inserted | Updated | Unchanged | Rows in table |
|---|---|---|---|---|
| customers | 0 | 0 | 150 | 150 |
| products | 0 | 0 | 36 | 36 |
| orders | 0 | 0 | 1020 | 1020 |
| order_items | 0 | 0 | 1762 | 1762 |

## Rejections by error code

| Error code | Rows |
|---|---|
| `E_FK_ORDER` | 9 |
| `E_MISSING_VALUE` | 4 |
| `E_DUPLICATE_RECORD` | 3 |
| `E_INVALID_PRICE` | 3 |
| `E_INVALID_QUANTITY` | 3 |
| `E_DUPLICATE_KEY` | 2 |
| `E_FK_CUSTOMER` | 2 |
| `E_FK_PRODUCT` | 2 |
| `E_FUTURE_DATE` | 2 |
| `E_INVALID_DISCOUNT` | 2 |
| `E_INVALID_ID` | 2 |
| `E_INVALID_NUMBER` | 2 |
| `E_ORDER_NO_ITEMS` | 2 |
| `E_DATE_OUT_OF_RANGE` | 1 |
| `E_DUPLICATE_EMAIL` | 1 |
| `E_DUPLICATE_NAME` | 1 |
| `E_INVALID_CATEGORY` | 1 |
| `E_INVALID_COUNTRY` | 1 |
| `E_INVALID_DATE` | 1 |
| `E_INVALID_EMAIL` | 1 |
| `E_INVALID_PAYMENT_METHOD` | 1 |
| `E_INVALID_STATUS` | 1 |
| `E_MALFORMED_ROW` | 1 |
| `E_ORDER_BEFORE_SIGNUP` | 1 |

## Database checks after load

- `PRAGMA integrity_check`: ok
- `PRAGMA foreign_key_check`: 0 violations
- Orders without order lines: 0

## Rejected rows

| File | Row | Key | Error codes | Reason |
|---|---|---|---|---|
| customers.csv | 151 | C0151 | E_MISSING_VALUE | email is required |
| customers.csv | 152 | C0152 | E_INVALID_EMAIL | email 'tom.hale@' is not a valid address |
| customers.csv | 153 | C0153 | E_INVALID_COUNTRY | country 'XX' is not a served market |
| customers.csv | 154 | C0154 | E_FUTURE_DATE | signup_date 2031-01-15 is in the future |
| customers.csv | 155 | C0155 | E_INVALID_DATE | signup_date '31/02/2025' is not a valid date |
| customers.csv | 156 | C0156 | E_MISSING_VALUE | first_name is required |
| customers.csv | 157 | CUST157 | E_INVALID_ID | customer_id 'CUST157' does not match the expected format |
| customers.csv | 158 | C0005 | E_DUPLICATE_RECORD | exact duplicate of row 5 |
| customers.csv | 159 | C0010 | E_DUPLICATE_KEY | customer_id C0010 already used in row 10 with different values |
| customers.csv | 160 | C0158 | E_DUPLICATE_EMAIL | email 'aoife.russo@example.org' already used in row 3 |
| customers.csv | 161 | C0159 | E_MALFORMED_ROW | 8 values for 7 columns |
| products.csv | 37 | P037 | E_INVALID_PRICE | unit_price must be greater than 0, got -5.00 |
| products.csv | 38 | P038 | E_INVALID_PRICE | unit_price must be greater than 0, got 0 |
| products.csv | 39 | P039 | E_INVALID_CATEGORY | category 'Garden' is not a known category |
| products.csv | 40 | P040 | E_DUPLICATE_NAME | product_name 'Wireless Earbuds' already used in row 1 |
| products.csv | 41 | P041 | E_INVALID_NUMBER | unit_price 'abc' is not a number |
| products.csv | 42 | P042 | E_INVALID_PRICE | unit_price 7500.00 is above the maximum of 5000.0 |
| products.csv | 43 | PRD-43 | E_INVALID_ID | product_id 'PRD-43' does not match the expected format |
| orders.csv | 1021 | O09001 | E_FK_CUSTOMER | customer C9999 does not exist |
| orders.csv | 1022 | O09002 | E_FK_CUSTOMER | customer C0151 was rejected |
| orders.csv | 1023 | O09003 | E_INVALID_STATUS | status 'shipped' is not one of cancelled, completed, pending, refunded |
| orders.csv | 1024 | O09004 | E_INVALID_PAYMENT_METHOD | payment_method 'crypto' is not one of bank_transfer, card, cash_on_delivery, paypal |
| orders.csv | 1025 | O09005 | E_FUTURE_DATE | order_date 2030-01-10 is in the future |
| orders.csv | 1026 | O09006 | E_ORDER_BEFORE_SIGNUP | order_date 2025-01-27 is before the customer's signup 2025-01-30 |
| orders.csv | 1027 | O09007 | E_DATE_OUT_OF_RANGE | order_date 2022-12-31 is before 2023-01-01 |
| orders.csv | 1028 | O09008 | E_MISSING_VALUE | status is required |
| orders.csv | 1029 | O09009 | E_ORDER_NO_ITEMS | order O09009 has no valid order lines |
| orders.csv | 1030 | O09010 | E_ORDER_NO_ITEMS | order O09010 has no valid order lines |
| orders.csv | 1031 | O00010 | E_DUPLICATE_RECORD | exact duplicate of row 10 |
| order_items.csv | 1763 | O09001|1 | E_FK_ORDER | order O09001 was rejected |
| order_items.csv | 1764 | O09002|1 | E_FK_ORDER | order O09002 was rejected |
| order_items.csv | 1765 | O09003|1 | E_FK_ORDER | order O09003 was rejected |
| order_items.csv | 1766 | O09004|1 | E_FK_ORDER | order O09004 was rejected |
| order_items.csv | 1767 | O09005|1 | E_FK_ORDER | order O09005 was rejected |
| order_items.csv | 1768 | O09006|1 | E_FK_ORDER | order O09006 was rejected |
| order_items.csv | 1769 | O09007|1 | E_FK_ORDER | order O09007 was rejected |
| order_items.csv | 1770 | O09008|1 | E_FK_ORDER | order O09008 was rejected |
| order_items.csv | 1771 | O99999|1 | E_FK_ORDER | order O99999 does not exist |
| order_items.csv | 1772 | O09010|1 | E_INVALID_QUANTITY | quantity 0 is outside 1-100 |
| order_items.csv | 1773 | O09010|2 | E_INVALID_QUANTITY | quantity 250 is outside 1-100 |
| order_items.csv | 1774 | O09010|3 | E_INVALID_QUANTITY | quantity must be a whole number, got 1.5 |
| order_items.csv | 1775 | O09010|4 | E_INVALID_DISCOUNT | discount_rate 75% is outside 0-50% |
| order_items.csv | 1776 | O09010|5 | E_INVALID_DISCOUNT | discount_rate 1.5 is ambiguous: use 0.10 or 10% |
| order_items.csv | 1777 | O09010|6 | E_MISSING_VALUE | unit_price is required |
| order_items.csv | 1778 | O09010|7 | E_FK_PRODUCT | product P999 does not exist |
| order_items.csv | 1779 | O09010|8 | E_FK_PRODUCT | product P037 was rejected |
| order_items.csv | 1780 | O09010|9 | E_INVALID_NUMBER | quantity 'x' is not a number |
| order_items.csv | 1781 | O00020|1 | E_DUPLICATE_RECORD | exact duplicate of row 33 |
| order_items.csv | 1782 | O00020|1 | E_DUPLICATE_KEY | order_id/line_number O00020/1 already used in row 33 with different values |

Each rejected row, with its original values, is also in `data/rejected/<entity>_rejected.csv` and in the `rejected_records` table.
