"""LOAD: write validated records to SQLite inside one transaction.

Modes
  upsert  (default) insert new keys, update changed rows, leave identical rows alone.
          Re-running the same files is therefore a no-op: 0 inserted, 0 updated.
  replace delete the four business tables, then insert everything from the source.

Any database error rolls the whole load back, so the database is never half-loaded.
All statements are parameterised; table and column names come from the fixed
TABLES mapping below, never from input data.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from .config import ROOT

SCHEMA_FILE = ROOT / "database" / "schema.sql"

# entity -> (table, key columns, all columns), in foreign-key order
TABLES: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    "customers": ("customers", ("customer_id",),
                  ("customer_id", "first_name", "last_name", "email", "city", "country", "signup_date")),
    "products": ("products", ("product_id",), ("product_id", "product_name", "category", "unit_price_cents")),
    "orders": ("orders", ("order_id",), ("order_id", "customer_id", "order_date", "status", "payment_method")),
    "order_items": ("order_items", ("order_id", "line_number"),
                    ("order_id", "line_number", "product_id", "quantity", "unit_price_cents", "discount_bp")),
}


class LoadError(Exception):
    pass


def connect(db_path: Path) -> sqlite3.Connection:
    db_path = Path(db_path)
    if str(db_path) != ":memory:":
        db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, isolation_level=None)  # explicit transactions only
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))


def _db_value(value):
    return value.isoformat() if isinstance(value, date) else value


def load_records(conn: sqlite3.Connection, records: dict[str, list[dict]], mode: str = "upsert") -> dict:
    """Load all entities in one transaction. Returns per-entity inserted/updated/unchanged counts."""
    if mode not in ("upsert", "replace"):
        raise ValueError(f"unknown load mode: {mode}")
    stats = {entity: {"inserted": 0, "updated": 0, "unchanged": 0} for entity in TABLES}
    try:
        conn.execute("BEGIN")
        if mode == "replace":
            for entity in reversed(list(TABLES)):
                conn.execute(f"DELETE FROM {TABLES[entity][0]}")  # noqa: S608 - fixed table names
        for entity, (table, key, columns) in TABLES.items():
            placeholders = ", ".join("?" for _ in columns)
            insert_sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"  # noqa: S608
            select_sql = (f"SELECT {', '.join(columns)} FROM {table} "  # noqa: S608
                          f"WHERE {' AND '.join(f'{k} = ?' for k in key)}")
            non_key = [c for c in columns if c not in key]
            update_sql = (f"UPDATE {table} SET {', '.join(f'{c} = ?' for c in non_key)} "  # noqa: S608
                          f"WHERE {' AND '.join(f'{k} = ?' for k in key)}")
            for record in records.get(entity, []):
                row = tuple(_db_value(record[c]) for c in columns)
                key_values = tuple(_db_value(record[k]) for k in key)
                existing = conn.execute(select_sql, key_values).fetchone() if mode == "upsert" else None
                if existing is None:
                    conn.execute(insert_sql, row)
                    stats[entity]["inserted"] += 1
                elif tuple(existing) == row:
                    stats[entity]["unchanged"] += 1
                else:
                    conn.execute(update_sql, tuple(_db_value(record[c]) for c in non_key) + key_values)
                    stats[entity]["updated"] += 1
        conn.execute("COMMIT")
    except sqlite3.Error as exc:
        conn.execute("ROLLBACK")
        raise LoadError(f"load rolled back: {exc}") from exc
    return stats


def table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {entity: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608
            for entity, (table, _, _) in TABLES.items()}
