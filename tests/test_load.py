import sqlite3
from datetime import date

import pytest

from src.load import LoadError, connect, init_db, load_records, table_counts

CUST = {"customer_id": "C0001", "first_name": "Ada", "last_name": "Lovelace", "email": "ada@example.com",
        "city": None, "country": "GB", "signup_date": date(2024, 1, 10)}
PROD = {"product_id": "P001", "product_name": "Notebook", "category": "Books", "unit_price_cents": 1000}
ORDER = {"order_id": "O00001", "customer_id": "C0001", "order_date": date(2025, 3, 1), "status": "completed",
         "payment_method": "card"}
ITEM = {"order_id": "O00001", "line_number": 1, "product_id": "P001", "quantity": 3, "unit_price_cents": 1000,
        "discount_bp": 1000}


def records(**overrides):
    base = {"customers": [CUST], "products": [PROD], "orders": [ORDER], "order_items": [ITEM]}
    base.update(overrides)
    return base


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "load.db")
    init_db(c)
    yield c
    c.close()


def test_schema_objects(conn):
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master")}
    assert {"customers", "products", "orders", "order_items", "etl_runs", "rejected_records", "v_order_lines",
            "v_order_totals", "v_sales", "idx_orders_customer"} <= names
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_init_db_is_idempotent(conn):
    init_db(conn)
    init_db(conn)


def test_insert_then_rerun_is_unchanged(conn):
    first = load_records(conn, records())
    assert all(s == {"inserted": 1, "updated": 0, "unchanged": 0} for s in first.values())
    second = load_records(conn, records())
    assert all(s == {"inserted": 0, "updated": 0, "unchanged": 1} for s in second.values())
    assert table_counts(conn) == {"customers": 1, "products": 1, "orders": 1, "order_items": 1}


def test_changed_row_is_updated(conn):
    load_records(conn, records())
    stats = load_records(conn, records(products=[{**PROD, "unit_price_cents": 1200}]))
    assert stats["products"] == {"inserted": 0, "updated": 1, "unchanged": 0}
    assert conn.execute("SELECT unit_price_cents FROM products").fetchone()[0] == 1200


def test_replace_mode_removes_rows_not_in_source(conn):
    load_records(conn, records(products=[PROD, {**PROD, "product_id": "P002", "product_name": "Pen"}]))
    load_records(conn, records(), mode="replace")
    assert table_counts(conn)["products"] == 1


def test_failure_rolls_back_everything(conn):
    bad_item = {**ITEM, "product_id": "P404"}  # foreign key violation
    with pytest.raises(LoadError):
        load_records(conn, records(order_items=[bad_item]))
    assert table_counts(conn) == {"customers": 0, "products": 0, "orders": 0, "order_items": 0}


def test_check_constraints_guard_the_tables(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO products VALUES ('P001', 'X', 'Books', -1)")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO customers VALUES ('C0001','A','B','a@example.com',NULL,'gb','2024-01-01')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO customers VALUES ('C0001','A','B','a@example.com',NULL,'GB','2024-13-01')")


def test_unique_email_constraint(conn):
    load_records(conn, records())
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO customers VALUES ('C0002','B','C','ada@example.com',NULL,'GB','2024-01-01')")


def test_views_compute_money_exactly(conn):
    load_records(conn, records())
    line = dict(conn.execute("SELECT gross_cents, discount_cents, net_cents FROM v_order_lines").fetchone())
    assert line == {"gross_cents": 3000, "discount_cents": 300, "net_cents": 2700}


def test_discount_rounds_half_up(conn):
    # 1 x 0.25 at 10 % = 0.025 -> 0.03 (half-up)
    load_records(conn, records(products=[{**PROD, "unit_price_cents": 25}],
                               order_items=[{**ITEM, "quantity": 1, "unit_price_cents": 25}]))
    assert conn.execute("SELECT discount_cents FROM v_order_lines").fetchone()[0] == 3


def test_unknown_mode(conn):
    with pytest.raises(ValueError):
        load_records(conn, records(), mode="append")


def test_values_are_bound_not_interpolated(conn):
    name = "Robert'); DROP TABLE products;--"
    load_records(conn, records(products=[{**PROD, "product_name": name}]))
    assert conn.execute("SELECT product_name FROM products").fetchone()[0] == name
