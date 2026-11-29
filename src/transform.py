"""TRANSFORM: normalise raw text values into typed, canonical values.

Every function returns the canonical value or raises FieldError with a stable
error code. They are pure functions, so each rule is unit-tested on its own.
The rules are documented in documentation/methodology.md.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

MONEY_SYMBOLS = "€$£  "


class FieldError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def clean_text(value: str | None) -> str | None:
    """Trim and collapse internal whitespace; empty becomes None (a missing value)."""
    if value is None:
        return None
    value = re.sub(r"\s+", " ", str(value)).strip()
    return value or None


def require(value: str | None, field: str) -> str:
    value = clean_text(value)
    if value is None:
        raise FieldError("E_MISSING_VALUE", f"{field} is required")
    return value


def normalise_id(value: str | None, field: str, pattern: str) -> str:
    value = require(value, field).upper().replace(" ", "")
    if not re.fullmatch(pattern, value):
        raise FieldError("E_INVALID_ID", f"{field} '{value}' does not match the expected format")
    return value


def normalise_name(value: str | None, field: str) -> str:
    """All-lower or all-upper names are title-cased; mixed case (e.g. 'McKenna') is kept."""
    value = require(value, field)
    if value.islower() or value.isupper():
        value = value.title()
    return value


def normalise_optional_name(value: str | None) -> str | None:
    value = clean_text(value)
    if value is None:
        return None
    return value.title() if (value.islower() or value.isupper()) else value


EMAIL_RE = re.compile(r"^[a-z0-9_%+-]+(\.[a-z0-9_%+-]+)*@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$")


def normalise_email(value: str | None) -> str:
    value = require(value, "email").lower().replace(" ", "")
    if len(value) > 254 or not EMAIL_RE.match(value):
        raise FieldError("E_INVALID_EMAIL", f"email '{value}' is not a valid address")
    return value


def parse_date(value: str | None, field: str, formats: tuple[str, ...]) -> date:
    """Accepts the configured formats (ISO first; day-first for slashed dates)."""
    value = require(value, field)
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise FieldError("E_INVALID_DATE", f"{field} '{value}' is not a valid date")


def parse_decimal(value: str | None, field: str) -> Decimal:
    """'24.90', '24,90', '€24.90', '1,299.00', '1.299,00' -> Decimal. Missing raises E_MISSING_VALUE."""
    value = require(value, field)
    text = value.strip(MONEY_SYMBOLS).replace(" ", "").replace(" ", "")
    if "," in text and "." in text:
        # the right-most separator is the decimal mark
        comma_is_decimal = text.rfind(",") > text.rfind(".")
        text = text.replace(".", "").replace(",", ".") if comma_is_decimal else text.replace(",", "")
    elif "," in text:
        whole, _, frac = text.rpartition(",")
        text = f"{whole}.{frac}" if len(frac) <= 2 and text.count(",") == 1 else text.replace(",", "")
    if not re.fullmatch(r"[+-]?\d+(\.\d+)?", text):
        raise FieldError("E_INVALID_NUMBER", f"{field} '{value}' is not a number")
    try:
        return Decimal(text)
    except InvalidOperation:  # pragma: no cover - guarded by the regex
        raise FieldError("E_INVALID_NUMBER", f"{field} '{value}' is not a number") from None


def parse_price_cents(value: str | None, field: str, max_price: float) -> int:
    amount = parse_decimal(value, field)
    if amount.as_tuple().exponent < -2:
        raise FieldError("E_INVALID_PRICE", f"{field} {amount} has more than 2 decimal places")
    if amount <= 0:
        raise FieldError("E_INVALID_PRICE", f"{field} must be greater than 0, got {amount}")
    if amount > Decimal(str(max_price)):
        raise FieldError("E_INVALID_PRICE", f"{field} {amount} is above the maximum of {max_price}")
    return int(amount * 100)


def parse_int(value: str | None, field: str) -> int:
    amount = parse_decimal(value, field)
    if amount != amount.to_integral_value():
        raise FieldError("E_INVALID_QUANTITY" if field == "quantity" else "E_INVALID_NUMBER",
                         f"{field} must be a whole number, got {amount}")
    return int(amount)


def parse_quantity(value: str | None, max_quantity: int) -> int:
    qty = parse_int(value, "quantity")
    if not 1 <= qty <= max_quantity:
        raise FieldError("E_INVALID_QUANTITY", f"quantity {qty} is outside 1-{max_quantity}")
    return qty


def parse_discount_bp(value: str | None, max_rate: float) -> tuple[int, bool]:
    """'10%', '0.10', '0,1' -> 1000 basis points. Missing -> (0, True): no discount (documented default)."""
    text = clean_text(value)
    if text is None:
        return 0, True
    is_percent = text.endswith("%")
    number = parse_decimal(text.rstrip("%"), "discount_rate")
    rate = number / 100 if is_percent else number
    if not is_percent and number > 1:
        raise FieldError("E_INVALID_DISCOUNT", f"discount_rate {text} is ambiguous: use 0.10 or 10%")
    if rate < 0 or rate > Decimal(str(max_rate)):
        raise FieldError("E_INVALID_DISCOUNT", f"discount_rate {text} is outside 0-{max_rate:.0%}")
    bp = rate * 10000
    if bp != bp.to_integral_value():
        raise FieldError("E_INVALID_DISCOUNT", f"discount_rate {text} is finer than 0.01 %")
    return int(bp), False


def normalise_choice(value: str | None, field: str, allowed: frozenset[str], aliases: dict,
                     code: str) -> str:
    raw = require(value, field)
    key = re.sub(r"[\s_-]+", " ", raw.lower()).strip()
    candidate = aliases.get(key, key.replace(" ", "_"))
    if candidate not in allowed:
        raise FieldError(code, f"{field} '{raw}' is not one of {', '.join(sorted(allowed))}")
    return candidate


def normalise_category(value: str | None, categories: frozenset[str]) -> str:
    raw = require(value, "category")
    lookup = {c.lower(): c for c in categories}
    key = re.sub(r"\s+", " ", raw).strip().lower().replace(" and ", " & ")
    if key not in lookup:
        raise FieldError("E_INVALID_CATEGORY", f"category '{raw}' is not a known category")
    return lookup[key]


def normalise_country(value: str | None, countries: frozenset[str]) -> str:
    raw = require(value, "country").upper()
    if not re.fullmatch(r"[A-Z]{2}", raw):
        raise FieldError("E_INVALID_COUNTRY", f"country '{raw}' is not a 2-letter ISO code")
    if raw not in countries:
        raise FieldError("E_INVALID_COUNTRY", f"country '{raw}' is not a served market")
    return raw
