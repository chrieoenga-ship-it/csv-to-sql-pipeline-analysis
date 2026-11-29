"""Settings and the source-file specification.

Settings come from config/settings.json; these environment variables override it:
    ETL_DB_PATH, ETL_SOURCE_DIR, ETL_REJECTED_DIR, ETL_PROCESSED_DIR, ETL_REPORTS_DIR, ETL_LOG_DIR
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_FILE = ROOT / "config" / "settings.json"


@dataclass(frozen=True)
class FileSpec:
    """One source CSV: its file name, required and optional columns, and key."""

    entity: str
    filename: str
    required: tuple[str, ...]
    optional: tuple[str, ...] = ()
    key: tuple[str, ...] = ()

    @property
    def columns(self) -> tuple[str, ...]:
        return self.required + self.optional


# Load order respects foreign keys: parents before children.
FILE_SPECS: tuple[FileSpec, ...] = (
    FileSpec("customers", "customers.csv",
             required=("customer_id", "first_name", "last_name", "email", "country", "signup_date"),
             optional=("city",), key=("customer_id",)),
    FileSpec("products", "products.csv",
             required=("product_id", "product_name", "category", "unit_price"), key=("product_id",)),
    FileSpec("orders", "orders.csv",
             required=("order_id", "customer_id", "order_date", "status", "payment_method"), key=("order_id",)),
    FileSpec("order_items", "order_items.csv",
             required=("order_id", "line_number", "product_id", "quantity", "unit_price"),
             optional=("discount_rate",), key=("order_id", "line_number")),
)
SPEC_BY_ENTITY = {s.entity: s for s in FILE_SPECS}


@dataclass(frozen=True)
class Settings:
    db_path: Path
    source_dir: Path
    rejected_dir: Path
    processed_dir: Path
    reports_dir: Path
    log_dir: Path
    date_formats: tuple[str, ...]
    earliest_date: date
    categories: frozenset[str]
    countries: frozenset[str]
    order_statuses: frozenset[str]
    status_aliases: dict = field(default_factory=dict)
    payment_methods: frozenset[str] = frozenset()
    payment_aliases: dict = field(default_factory=dict)
    max_quantity: int = 100
    max_unit_price: float = 5000.0
    max_discount_rate: float = 0.5
    revenue_statuses: tuple[str, ...] = ("completed",)
    as_of: date | None = None  # reference date for "future date" checks; None = today

    @property
    def today(self) -> date:
        return self.as_of or date.today()

    def with_overrides(self, **changes) -> Settings:
        return replace(self, **changes)


def _path(value: str, base: Path) -> Path:
    p = Path(value)
    return p if p.is_absolute() else base / p


def load_settings(path: Path | None = None, env: dict | None = None, base: Path | None = None) -> Settings:
    env = os.environ if env is None else env
    base = base or ROOT
    with open(path or SETTINGS_FILE, encoding="utf-8") as fh:
        raw = json.load(fh)
    return Settings(
        db_path=_path(env.get("ETL_DB_PATH", raw["database_path"]), base),
        source_dir=_path(env.get("ETL_SOURCE_DIR", raw["source_dir"]), base),
        rejected_dir=_path(env.get("ETL_REJECTED_DIR", raw["rejected_dir"]), base),
        processed_dir=_path(env.get("ETL_PROCESSED_DIR", raw.get("processed_dir", "data/processed")), base),
        reports_dir=_path(env.get("ETL_REPORTS_DIR", raw["reports_dir"]), base),
        log_dir=_path(env.get("ETL_LOG_DIR", raw["log_dir"]), base),
        date_formats=tuple(raw["date_formats"]),
        earliest_date=date.fromisoformat(raw["earliest_date"]),
        categories=frozenset(raw["categories"]),
        countries=frozenset(raw["countries"]),
        order_statuses=frozenset(raw["order_statuses"]),
        status_aliases={k.lower(): v for k, v in raw.get("status_aliases", {}).items()},
        payment_methods=frozenset(raw["payment_methods"]),
        payment_aliases={k.lower(): v for k, v in raw.get("payment_aliases", {}).items()},
        max_quantity=int(raw["max_quantity"]),
        max_unit_price=float(raw["max_unit_price"]),
        max_discount_rate=float(raw["max_discount_rate"]),
        revenue_statuses=tuple(raw.get("revenue_statuses", ["completed"])),
    )
