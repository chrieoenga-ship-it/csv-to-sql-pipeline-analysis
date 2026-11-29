"""Field rules on single records, cross-record rules, and the full quality-test oracle."""

from collections import Counter

import pytest

from src.config import FILE_SPECS, ROOT
from src.extract import SourceRow, extract_all
from src.validate import validate_customer, validate_dataset, validate_item, validate_order, validate_product

GOOD_CUSTOMER = {"customer_id": "C0001", "first_name": "Ada", "last_name": "Lovelace", "email": "ada@example.com",
                 "city": "London", "country": "GB", "signup_date": "2024-01-10"}
GOOD_ITEM = {"order_id": "O00001", "line_number": "1", "product_id": "P001", "quantity": "2", "unit_price": "10.00",
             "discount_rate": ""}


def row(values, error=None):
    return SourceRow(1, dict(values), error)


def test_valid_customer(settings):
    r = validate_customer(row(GOOD_CUSTOMER), settings)
    assert r.valid and r.clean["signup_date"].isoformat() == "2024-01-10"


@pytest.mark.parametrize("field, value, code", [
    ("email", "", "E_MISSING_VALUE"), ("email", "ada@", "E_INVALID_EMAIL"), ("country", "XX", "E_INVALID_COUNTRY"),
    ("signup_date", "2026-06-01", "E_FUTURE_DATE"), ("signup_date", "2022-12-31", "E_DATE_OUT_OF_RANGE"),
    ("signup_date", "31/02/2025", "E_INVALID_DATE"), ("customer_id", "C1", "E_INVALID_ID"),
    ("last_name", "  ", "E_MISSING_VALUE"),
])
def test_customer_field_errors(settings, field, value, code):
    r = validate_customer(row({**GOOD_CUSTOMER, field: value}), settings)
    assert r.codes == [code]


def test_all_field_errors_are_collected(settings):
    r = validate_customer(row({**GOOD_CUSTOMER, "email": "bad", "country": "XX", "first_name": ""}), settings)
    assert set(r.codes) == {"E_INVALID_EMAIL", "E_INVALID_COUNTRY", "E_MISSING_VALUE"}


def test_missing_optional_city_is_defaulted(settings):
    r = validate_customer(row({**GOOD_CUSTOMER, "city": ""}), settings)
    assert r.valid and r.clean["city"] is None and r.defaulted == ["city"]


def test_normalised_fields_are_tracked(settings):
    r = validate_customer(row({**GOOD_CUSTOMER, "email": "ADA@EXAMPLE.COM", "signup_date": "10/01/2024"}), settings)
    assert r.valid and set(r.normalised) == {"email", "signup_date"}


def test_malformed_row_error_is_kept(settings):
    r = validate_customer(row(GOOD_CUSTOMER, ("E_MALFORMED_ROW", "8 values for 7 columns")), settings)
    assert r.codes == ["E_MALFORMED_ROW"]


def test_product_rules(settings):
    good = {"product_id": "P001", "product_name": "Pen", "category": "books", "unit_price": "€1,50"}
    r = validate_product(row(good), settings)
    assert r.valid and r.clean == {"product_id": "P001", "product_name": "Pen", "category": "Books",
                                   "unit_price_cents": 150}
    assert validate_product(row({**good, "category": "Garden"}), settings).codes == ["E_INVALID_CATEGORY"]


def test_order_rules(settings):
    good = {"order_id": "O00001", "customer_id": "C0001", "order_date": "2025-01-05", "status": "Complete",
            "payment_method": "COD"}
    r = validate_order(row(good), settings)
    assert r.valid and (r.clean["status"], r.clean["payment_method"]) == ("completed", "cash_on_delivery")
    assert validate_order(row({**good, "status": "shipped"}), settings).codes == ["E_INVALID_STATUS"]
    assert validate_order(row({**good, "payment_method": "crypto"}), settings).codes == ["E_INVALID_PAYMENT_METHOD"]


def test_item_rules(settings):
    r = validate_item(row(GOOD_ITEM), settings)
    assert r.valid and r.clean["discount_bp"] == 0 and r.defaulted == ["discount_rate"]
    assert validate_item(row({**GOOD_ITEM, "discount_rate": "60%"}), settings).codes == ["E_INVALID_DISCOUNT"]
    assert validate_item(row({**GOOD_ITEM, "line_number": "0"}), settings).codes == ["E_INVALID_NUMBER"]


def _dataset(tiny_source, settings):
    return validate_dataset(extract_all(tiny_source, FILE_SPECS), settings)


def test_tiny_dataset_is_fully_valid(tiny_source, settings):
    v = _dataset(tiny_source, settings)
    assert not v.rejected()
    assert {e: s["valid"] for e, s in v.stats().items()} == {"customers": 2, "products": 2, "orders": 2,
                                                            "order_items": 3}


def _append(path, line):
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def test_exact_duplicate_and_key_conflict(tiny_source, settings):
    _append(tiny_source / "products.csv", "P001,Notebook,Books,10.00")
    _append(tiny_source / "products.csv", "P002,Desk Lamp,Home & Kitchen,30.00")
    codes = [r.codes for r in _dataset(tiny_source, settings).rejected()]
    assert codes == [["E_DUPLICATE_RECORD"], ["E_DUPLICATE_KEY"]]


def test_duplicate_email(tiny_source, settings):
    _append(tiny_source / "customers.csv", "C0003,Ada,Byron,ADA@example.com,Paris,FR,2024-05-01")
    assert [r.codes for r in _dataset(tiny_source, settings).rejected()] == [["E_DUPLICATE_EMAIL"]]


def test_order_with_unknown_customer_cascades_to_items(tiny_source, settings):
    _append(tiny_source / "orders.csv", "O00003,C0099,2025-04-01,completed,card")
    _append(tiny_source / "order_items.csv", "O00003,1,P001,1,10.00,")
    rejected = {(r.entity, tuple(r.codes)) for r in _dataset(tiny_source, settings).rejected()}
    assert rejected == {("orders", ("E_FK_CUSTOMER",)), ("order_items", ("E_FK_ORDER",))}


def test_rejected_parent_cascades(tiny_source, settings):
    _append(tiny_source / "customers.csv", "C0003,Grace,Hopper,not-an-email,New York,US,2024-05-01")
    _append(tiny_source / "orders.csv", "O00003,C0003,2025-04-01,completed,card")
    _append(tiny_source / "order_items.csv", "O00003,1,P001,1,10.00,")
    v = _dataset(tiny_source, settings)
    by_entity = {r.entity: r for r in v.rejected()}
    assert "was rejected" in by_entity["orders"].issues[0].message
    assert by_entity["order_items"].codes == ["E_FK_ORDER"]


def test_unknown_product(tiny_source, settings):
    _append(tiny_source / "order_items.csv", "O00001,3,P777,1,10.00,")
    assert [r.codes for r in _dataset(tiny_source, settings).rejected()] == [["E_FK_PRODUCT"]]


def test_order_before_signup(tiny_source, settings):
    _append(tiny_source / "orders.csv", "O00003,C0001,2024-01-01,completed,card")
    _append(tiny_source / "order_items.csv", "O00003,1,P001,1,10.00,")
    codes = {r.entity: r.codes for r in _dataset(tiny_source, settings).rejected()}
    assert codes == {"orders": ["E_ORDER_BEFORE_SIGNUP"], "order_items": ["E_FK_ORDER"]}


def test_order_without_valid_lines(tiny_source, settings):
    _append(tiny_source / "orders.csv", "O00003,C0001,2025-04-01,completed,card")
    _append(tiny_source / "order_items.csv", "O00003,1,P001,0,10.00,")
    codes = {r.entity: r.codes for r in _dataset(tiny_source, settings).rejected()}
    assert codes == {"order_items": ["E_INVALID_QUANTITY"], "orders": ["E_ORDER_NO_ITEMS"]}


def test_clean_raw_data_has_no_rejections(settings):
    v = validate_dataset(extract_all(ROOT / "data" / "raw", FILE_SPECS), settings)
    assert v.rejected() == [] and v.warnings == []


def test_quality_test_matches_manifest_exactly(settings, manifest):
    """The oracle: every injected row is rejected with exactly the expected codes, and nothing else is."""
    v = validate_dataset(extract_all(ROOT / "data" / "quality_test", FILE_SPECS), settings)
    got = {(r.entity, r.row_number): sorted(r.codes) for r in v.rejected()}
    want = {(m["entity"], int(m["source_row"])): sorted(m["expected_codes"].split(";")) for m in manifest}
    assert got == want


def test_quality_test_valid_rows_equal_clean_rows(settings):
    clean = validate_dataset(extract_all(ROOT / "data" / "raw", FILE_SPECS), settings)
    dirty = validate_dataset(extract_all(ROOT / "data" / "quality_test", FILE_SPECS), settings)
    for spec in FILE_SPECS:
        assert dirty.valid(spec.entity) == clean.valid(spec.entity)


def test_every_documented_error_code_is_exercised(settings, manifest):
    codes = Counter(c for m in manifest for c in m["expected_codes"].split(";"))
    for code in ["E_MISSING_VALUE", "E_INVALID_ID", "E_INVALID_EMAIL", "E_INVALID_DATE", "E_FUTURE_DATE",
                 "E_DATE_OUT_OF_RANGE", "E_INVALID_NUMBER", "E_INVALID_PRICE", "E_INVALID_QUANTITY",
                 "E_INVALID_DISCOUNT", "E_INVALID_CATEGORY", "E_INVALID_STATUS", "E_INVALID_PAYMENT_METHOD",
                 "E_INVALID_COUNTRY", "E_DUPLICATE_RECORD", "E_DUPLICATE_KEY", "E_DUPLICATE_EMAIL",
                 "E_DUPLICATE_NAME", "E_FK_CUSTOMER", "E_FK_ORDER", "E_FK_PRODUCT", "E_ORDER_NO_ITEMS",
                 "E_ORDER_BEFORE_SIGNUP", "E_MALFORMED_ROW"]:
        assert codes[code] >= 1, code
