from pathlib import Path

import pytest

from src.config import FILE_SPECS, ROOT, SPEC_BY_ENTITY
from src.extract import ExtractError, extract_all, extract_file, normalise_column

PRODUCTS = SPEC_BY_ENTITY["products"]
CUSTOMERS = SPEC_BY_ENTITY["customers"]


def write(path: Path, text: str, encoding="utf-8") -> Path:
    path.write_bytes(text.encode(encoding))
    return path


@pytest.mark.parametrize("raw, expected", [
    ("customer_id", "customer_id"), ("  Customer ID ", "customer_id"), ("Unit-Price", "unit_price"),
    ("ORDER_ID", "order_id"), ("discount rate (%)", "discount_rate"),
])
def test_normalise_column(raw, expected):
    assert normalise_column(raw) == expected


def test_extracts_all_raw_files():
    result = extract_all(ROOT / "data" / "raw", FILE_SPECS)
    assert {e: len(x.rows) for e, x in result.items()} == {
        "customers": 150, "products": 36, "orders": 1020, "order_items": 1762}
    assert all(len(x.sha256) == 64 for x in result.values())


def test_header_names_are_normalised(tmp_path):
    f = write(tmp_path / "p.csv", " Product ID ,Product Name,CATEGORY,Unit Price\nP001,Pen,Books,1.00\n")
    result = extract_file(f, PRODUCTS)
    assert result.rows[0].values["product_id"] == "P001"
    assert result.renamed_columns[" Product ID "] == "product_id"


def test_utf8_bom_is_accepted(tmp_path):
    f = write(tmp_path / "p.csv", "﻿product_id,product_name,category,unit_price\nP001,Pen,Books,1.00\n")
    assert extract_file(f, PRODUCTS).rows[0].values["product_id"] == "P001"


def test_non_utf8_file_is_rejected(tmp_path):
    f = write(tmp_path / "p.csv", "product_id,product_name,category,unit_price\nP001,Crème,Books,1.00\n", "latin-1")
    with pytest.raises(ExtractError) as exc:
        extract_file(f, PRODUCTS)
    assert exc.value.code == "E_ENCODING"


def test_missing_file(tmp_path):
    with pytest.raises(ExtractError) as exc:
        extract_file(tmp_path / "nope.csv", PRODUCTS)
    assert exc.value.code == "E_FILE_NOT_FOUND"


def test_missing_required_column(tmp_path):
    f = write(tmp_path / "p.csv", "product_id,product_name,unit_price\nP001,Pen,1.00\n")
    with pytest.raises(ExtractError) as exc:
        extract_file(f, PRODUCTS)
    assert exc.value.code == "E_MISSING_COLUMNS" and "category" in exc.value.message


def test_duplicate_columns(tmp_path):
    f = write(tmp_path / "p.csv", "product_id,Product ID,product_name,category,unit_price\n")
    with pytest.raises(ExtractError) as exc:
        extract_file(f, PRODUCTS)
    assert exc.value.code == "E_DUPLICATE_COLUMNS"


@pytest.mark.parametrize("text", ["", "   \n", "product_id,product_name,category,unit_price\n"])
def test_empty_or_header_only_file_gives_zero_rows(tmp_path, text):
    result = extract_file(write(tmp_path / "p.csv", text), PRODUCTS)
    assert result.rows == [] and result.is_empty


def test_optional_column_may_be_absent(tmp_path):
    f = write(tmp_path / "c.csv", "customer_id,first_name,last_name,email,country,signup_date\n"
                                  "C0001,A,B,a@example.com,FR,2024-01-01\n")
    assert extract_file(f, CUSTOMERS).rows[0].values["city"] is None


def test_unexpected_columns_are_reported_and_ignored(tmp_path):
    f = write(tmp_path / "p.csv", "product_id,product_name,category,unit_price,colour\nP001,Pen,Books,1.00,red\n")
    result = extract_file(f, PRODUCTS)
    assert result.unexpected_columns == ["colour"]
    assert "colour" not in result.rows[0].values


def test_malformed_rows_are_flagged_not_fatal(tmp_path):
    f = write(tmp_path / "p.csv", "product_id,product_name,category,unit_price\n"
                                  "P001,Pen,Books,1.00,EXTRA\nP002,Cup\nP003,Mug,Home & Kitchen,4.00\n")
    rows = extract_file(f, PRODUCTS).rows
    assert [r.error[0] if r.error else None for r in rows] == ["E_MALFORMED_ROW", "E_MALFORMED_ROW", None]


def test_blank_lines_skipped_and_row_numbers_kept(tmp_path):
    f = write(tmp_path / "p.csv", "product_id,product_name,category,unit_price\nP001,Pen,Books,1\n\n"
                                  "P002,Cup,Books,2\n")
    assert [r.row_number for r in extract_file(f, PRODUCTS).rows] == [1, 3]


def test_quoted_values_with_commas(tmp_path):
    f = write(tmp_path / "p.csv", 'product_id,product_name,category,unit_price\nP001,"Pen, blue",Books,"1,50"\n')
    values = extract_file(f, PRODUCTS).rows[0].values
    assert values["product_name"] == "Pen, blue" and values["unit_price"] == "1,50"
