from datetime import date

import pytest

from src import transform as t
from src.config import load_settings

S = load_settings()


def code_of(fn, *args):
    with pytest.raises(t.FieldError) as exc:
        fn(*args)
    return exc.value.code


@pytest.mark.parametrize("raw, expected", [
    ("2025-03-04", date(2025, 3, 4)), ("04/03/2025", date(2025, 3, 4)), ("2025/03/04", date(2025, 3, 4)),
    ("04-03-2025", date(2025, 3, 4)), ("04 Mar 2025", date(2025, 3, 4)), ("4 March 2025", date(2025, 3, 4)),
    (" 2025-03-04 ", date(2025, 3, 4)),
])
def test_parse_date_formats(raw, expected):
    assert t.parse_date(raw, "d", S.date_formats) == expected


@pytest.mark.parametrize("raw, code", [
    ("31/02/2025", "E_INVALID_DATE"), ("2025-13-01", "E_INVALID_DATE"), ("yesterday", "E_INVALID_DATE"),
    ("", "E_MISSING_VALUE"), (None, "E_MISSING_VALUE"),
])
def test_parse_date_errors(raw, code):
    assert code_of(t.parse_date, raw, "d", S.date_formats) == code


@pytest.mark.parametrize("raw, cents", [
    ("24.90", 2490), ("24,90", 2490), ("€24.90", 2490), ("24.90 €", 2490), (" 24.9 ", 2490), ("1,299.00", 129900),
    ("1.299,00", 129900), ("5000", 500000), ("0.01", 1),
])
def test_price_parsing(raw, cents):
    assert t.parse_price_cents(raw, "unit_price", 5000) == cents


@pytest.mark.parametrize("raw, code", [
    ("-5.00", "E_INVALID_PRICE"), ("0", "E_INVALID_PRICE"), ("5000.01", "E_INVALID_PRICE"),
    ("1.999", "E_INVALID_PRICE"), ("abc", "E_INVALID_NUMBER"), ("12..5", "E_INVALID_NUMBER"),
    ("", "E_MISSING_VALUE"),
])
def test_price_errors(raw, code):
    assert code_of(t.parse_price_cents, raw, "unit_price", 5000) == code


@pytest.mark.parametrize("raw, qty", [("1", 1), (" 3 ", 3), ("100", 100), ("2.0", 2)])
def test_quantity(raw, qty):
    assert t.parse_quantity(raw, 100) == qty


@pytest.mark.parametrize("raw, code", [
    ("0", "E_INVALID_QUANTITY"), ("-1", "E_INVALID_QUANTITY"), ("101", "E_INVALID_QUANTITY"),
    ("1.5", "E_INVALID_QUANTITY"), ("two", "E_INVALID_NUMBER"), ("", "E_MISSING_VALUE"),
])
def test_quantity_errors(raw, code):
    assert code_of(t.parse_quantity, raw, 100) == code


@pytest.mark.parametrize("raw, bp, defaulted", [
    ("", 0, True), (None, 0, True), ("0", 0, False), ("0.10", 1000, False), ("10%", 1000, False),
    ("0,15", 1500, False), ("0.05", 500, False), ("50%", 5000, False), ("12.5%", 1250, False),
])
def test_discount(raw, bp, defaulted):
    assert t.parse_discount_bp(raw, 0.5) == (bp, defaulted)


@pytest.mark.parametrize("raw", ["75%", "0.51", "1.5", "-0.1", "0.123%", "lots"])
def test_discount_errors(raw):
    assert code_of(t.parse_discount_bp, raw, 0.5) in ("E_INVALID_DISCOUNT", "E_INVALID_NUMBER")


@pytest.mark.parametrize("raw, expected", [
    ("Completed", "completed"), ("COMPLETE", "completed"), (" pending ", "pending"), ("Canceled", "cancelled"),
    ("refund", "refunded"),
])
def test_status_aliases(raw, expected):
    assert t.normalise_choice(raw, "status", S.order_statuses, S.status_aliases, "E_INVALID_STATUS") == expected


@pytest.mark.parametrize("raw, expected", [
    ("Credit Card", "card"), ("debit card", "card"), ("PayPal", "paypal"), ("Pay Pal", "paypal"),
    ("Bank Transfer", "bank_transfer"), ("bank_transfer", "bank_transfer"), ("COD", "cash_on_delivery"),
    ("Cash-on-Delivery", "cash_on_delivery"),
])
def test_payment_aliases(raw, expected):
    assert t.normalise_choice(raw, "payment_method", S.payment_methods, S.payment_aliases,
                              "E_INVALID_PAYMENT_METHOD") == expected


def test_unknown_choice():
    assert code_of(t.normalise_choice, "shipped", "status", S.order_statuses, S.status_aliases,
                   "E_INVALID_STATUS") == "E_INVALID_STATUS"


@pytest.mark.parametrize("raw, expected", [
    ("Books", "Books"), ("books", "Books"), ("HOME & KITCHEN", "Home & Kitchen"),
    ("Home and Kitchen", "Home & Kitchen"), ("  Toys   &  Games ", "Toys & Games"),
])
def test_category(raw, expected):
    assert t.normalise_category(raw, S.categories) == expected


def test_unknown_category():
    assert code_of(t.normalise_category, "Garden", S.categories) == "E_INVALID_CATEGORY"


@pytest.mark.parametrize("raw, expected", [
    ("ADA@EXAMPLE.COM", "ada@example.com"), (" ada.l@example.co.uk", "ada.l@example.co.uk"),
])
def test_email(raw, expected):
    assert t.normalise_email(raw) == expected


@pytest.mark.parametrize("raw", ["ada@", "@example.com", "ada.example.com", "ada@example", "a..b@example.com"])
def test_invalid_email(raw):
    assert code_of(t.normalise_email, raw) == "E_INVALID_EMAIL"


@pytest.mark.parametrize("raw, expected", [("fr", "FR"), (" GB ", "GB")])
def test_country(raw, expected):
    assert t.normalise_country(raw, S.countries) == expected


@pytest.mark.parametrize("raw", ["XX", "FRA", "F1"])
def test_invalid_country(raw):
    assert code_of(t.normalise_country, raw, S.countries) == "E_INVALID_COUNTRY"


@pytest.mark.parametrize("raw, expected", [
    ("ada", "Ada"), ("LOVELACE", "Lovelace"), ("McKenna", "McKenna"), ("  Ada   Mary ", "Ada Mary"),
])
def test_names(raw, expected):
    assert t.normalise_name(raw, "first_name") == expected


@pytest.mark.parametrize("raw, ok", [("C0001", True), ("c0001", True), ("C001", False), ("CUST1", False)])
def test_ids(raw, ok):
    if ok:
        assert t.normalise_id(raw, "customer_id", r"C\d{4}") == "C0001"
    else:
        assert code_of(t.normalise_id, raw, "customer_id", r"C\d{4}") == "E_INVALID_ID"


def test_clean_text():
    assert t.clean_text("  a \t b  ") == "a b"
    assert t.clean_text("   ") is None
