"""Shared fixtures. Every test uses a temporary database and temporary output folders."""

from __future__ import annotations

import csv
import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from src.config import ROOT, load_settings
from src.logging_setup import setup_logging

DATA = ROOT / "data"
AS_OF = date(2026, 1, 15)  # fixed reference date so "future date" tests never drift


@pytest.fixture(autouse=True)
def _quiet_logs():
    setup_logging(None)


@pytest.fixture
def settings(tmp_path):
    return load_settings().with_overrides(
        db_path=tmp_path / "test.db", rejected_dir=tmp_path / "rejected", processed_dir=tmp_path / "processed",
        reports_dir=tmp_path / "reports", log_dir=tmp_path / "logs", as_of=AS_OF)


@pytest.fixture
def expected():
    return json.loads((DATA / "expected" / "clean_expected.json").read_text(encoding="utf-8"))


@pytest.fixture
def manifest():
    with open(DATA / "expected" / "quality_test_manifest.csv", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture
def source_copy(tmp_path):
    """A writable copy of data/raw that a test may edit."""
    target = tmp_path / "source"
    shutil.copytree(DATA / "raw", target)
    return target


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)
    return path


@pytest.fixture
def tiny_source(tmp_path):
    """A minimal, hand-checkable dataset: 2 customers, 2 products, 2 orders, 3 lines."""
    d = tmp_path / "tiny"
    d.mkdir()
    write_csv(d / "customers.csv",
              ["customer_id", "first_name", "last_name", "email", "city", "country", "signup_date"],
              [["C0001", "Ada", "Lovelace", "ada@example.com", "London", "GB", "2024-01-10"],
               ["C0002", "Alan", "Turing", "alan@example.com", "", "GB", "2024-02-01"]])
    write_csv(d / "products.csv", ["product_id", "product_name", "category", "unit_price"],
              [["P001", "Notebook", "Books", "10.00"], ["P002", "Lamp", "Home & Kitchen", "25.50"]])
    write_csv(d / "orders.csv", ["order_id", "customer_id", "order_date", "status", "payment_method"],
              [["O00001", "C0001", "2025-03-01", "completed", "card"],
               ["O00002", "C0002", "2025-03-02", "cancelled", "paypal"]])
    write_csv(d / "order_items.csv",
              ["order_id", "line_number", "product_id", "quantity", "unit_price", "discount_rate"],
              [["O00001", "1", "P001", "3", "10.00", "10%"],     # 30.00 - 3.00 = 27.00
               ["O00001", "2", "P002", "1", "25.50", ""],        # 25.50
               ["O00002", "1", "P002", "2", "25.50", "0.05"]])   # 51.00 - 2.55 = 48.45 (cancelled)
    return d
