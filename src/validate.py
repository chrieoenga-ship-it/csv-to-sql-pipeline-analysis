"""Data validation: field rules per record, then cross-record rules.

Field rules come from transform.py. Cross-record rules, in order:
  1. duplicates within each file (same key and same content, or same key with different content)
  2. unique customer emails and unique product names
  3. orders -> customers foreign key, and order date not before the customer's signup date
  4. order_items -> orders and order_items -> products foreign keys
  5. an order must keep at least one valid line

Nothing is deleted silently: every rejected row keeps its raw values and all its error codes.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date

from .config import FILE_SPECS, Settings
from .extract import ExtractResult, SourceRow
from .transform import (
    FieldError,
    normalise_category,
    normalise_choice,
    normalise_country,
    normalise_email,
    normalise_id,
    normalise_name,
    normalise_optional_name,
    parse_date,
    parse_discount_bp,
    parse_int,
    parse_price_cents,
    parse_quantity,
    require,
)

CUSTOMER_ID = r"C\d{4}"
PRODUCT_ID = r"P\d{3}"
ORDER_ID = r"O\d{5}"


@dataclass
class Issue:
    code: str
    field: str | None
    message: str


@dataclass
class RecordResult:
    entity: str
    row_number: int
    raw: dict
    clean: dict | None = None
    issues: list[Issue] = field(default_factory=list)
    normalised: list[str] = field(default_factory=list)  # fields whose text changed during normalisation
    defaulted: list[str] = field(default_factory=list)   # optional fields filled by a documented default

    @property
    def valid(self) -> bool:
        return not self.issues

    @property
    def codes(self) -> list[str]:
        return [i.code for i in self.issues]

    def reject(self, code: str, field_name: str | None, message: str) -> None:
        self.issues.append(Issue(code, field_name, message))

    def key(self, entity_key: tuple[str, ...]) -> str | None:
        src = self.clean or {}
        vals = [src.get(k) if src.get(k) is not None else (self.raw.get(k) or "") for k in entity_key]
        return "|".join(str(v) for v in vals) if any(vals) else None


@dataclass
class DatasetValidation:
    results: dict[str, list[RecordResult]]
    warnings: list[str] = field(default_factory=list)

    def valid(self, entity: str) -> list[dict]:
        return [r.clean for r in self.results[entity] if r.valid]

    def rejected(self) -> list[RecordResult]:
        return [r for entity in self.results for r in self.results[entity] if not r.valid]

    def stats(self) -> dict:
        out = {}
        for entity, rows in self.results.items():
            codes = Counter(c for r in rows for c in r.codes)
            out[entity] = {
                "source_rows": len(rows),
                "valid": sum(r.valid for r in rows),
                "rejected": sum(not r.valid for r in rows),
                "duplicates": sum(1 for r in rows if any(c.startswith("E_DUPLICATE") for c in r.codes)),
                "missing_required_values": codes.get("E_MISSING_VALUE", 0),
                "defaulted_optional_values": sum(len(r.defaulted) for r in rows),
                "normalised_values": sum(len(r.normalised) for r in rows),
                "issues_by_code": dict(sorted(codes.items())),
            }
        return out


def _field(result: RecordResult, name: str, fn, *args):
    """Run one field rule; record the issue instead of raising."""
    try:
        value = fn(*args)
    except FieldError as exc:
        result.reject(exc.code, name, exc.message)
        return None
    raw = result.raw.get(name)
    if raw is not None and value is not None and str(raw) != _render(name, value):
        result.normalised.append(name)
    return value


def _render(name: str, value) -> str:
    """The canonical text form of a value, used to count values that normalisation changed."""
    if isinstance(value, date):
        return value.isoformat()
    if name == "unit_price":
        return f"{value // 100}.{value % 100:02d}"
    return str(value)


def _start(entity: str, row: SourceRow) -> RecordResult:
    result = RecordResult(entity, row.row_number, dict(row.values))
    if row.error:
        result.reject(row.error[0], None, row.error[1])
    return result


def _check_not_future(result: RecordResult, name: str, value: date | None, s: Settings) -> None:
    if value is None:
        return
    if value > s.today:
        result.reject("E_FUTURE_DATE", name, f"{name} {value} is in the future")
    elif value < s.earliest_date:
        result.reject("E_DATE_OUT_OF_RANGE", name, f"{name} {value} is before {s.earliest_date}")


def validate_customer(row: SourceRow, s: Settings) -> RecordResult:
    r = _start("customers", row)
    v = row.values
    clean = {
        "customer_id": _field(r, "customer_id", normalise_id, v.get("customer_id"), "customer_id", CUSTOMER_ID),
        "first_name": _field(r, "first_name", normalise_name, v.get("first_name"), "first_name"),
        "last_name": _field(r, "last_name", normalise_name, v.get("last_name"), "last_name"),
        "email": _field(r, "email", normalise_email, v.get("email")),
        "city": _field(r, "city", normalise_optional_name, v.get("city")),
        "country": _field(r, "country", normalise_country, v.get("country"), s.countries),
        "signup_date": _field(r, "signup_date", parse_date, v.get("signup_date"), "signup_date", s.date_formats),
    }
    _check_not_future(r, "signup_date", clean["signup_date"], s)
    if clean["city"] is None:
        r.defaulted.append("city")
    r.clean = clean
    return r


def validate_product(row: SourceRow, s: Settings) -> RecordResult:
    r = _start("products", row)
    v = row.values
    r.clean = {
        "product_id": _field(r, "product_id", normalise_id, v.get("product_id"), "product_id", PRODUCT_ID),
        "product_name": _field(r, "product_name", require, v.get("product_name"), "product_name"),
        "category": _field(r, "category", normalise_category, v.get("category"), s.categories),
        "unit_price_cents": _field(r, "unit_price", parse_price_cents, v.get("unit_price"), "unit_price",
                                   s.max_unit_price),
    }
    return r


def validate_order(row: SourceRow, s: Settings) -> RecordResult:
    r = _start("orders", row)
    v = row.values
    clean = {
        "order_id": _field(r, "order_id", normalise_id, v.get("order_id"), "order_id", ORDER_ID),
        "customer_id": _field(r, "customer_id", normalise_id, v.get("customer_id"), "customer_id", CUSTOMER_ID),
        "order_date": _field(r, "order_date", parse_date, v.get("order_date"), "order_date", s.date_formats),
        "status": _field(r, "status", normalise_choice, v.get("status"), "status", s.order_statuses,
                         s.status_aliases, "E_INVALID_STATUS"),
        "payment_method": _field(r, "payment_method", normalise_choice, v.get("payment_method"), "payment_method",
                                 s.payment_methods, s.payment_aliases, "E_INVALID_PAYMENT_METHOD"),
    }
    _check_not_future(r, "order_date", clean["order_date"], s)
    r.clean = clean
    return r


def validate_item(row: SourceRow, s: Settings) -> RecordResult:
    r = _start("order_items", row)
    v = row.values
    clean = {
        "order_id": _field(r, "order_id", normalise_id, v.get("order_id"), "order_id", ORDER_ID),
        "line_number": _field(r, "line_number", parse_int, v.get("line_number"), "line_number"),
        "product_id": _field(r, "product_id", normalise_id, v.get("product_id"), "product_id", PRODUCT_ID),
        "quantity": _field(r, "quantity", parse_quantity, v.get("quantity"), s.max_quantity),
        "unit_price_cents": _field(r, "unit_price", parse_price_cents, v.get("unit_price"), "unit_price",
                                   s.max_unit_price),
    }
    if clean["line_number"] is not None and clean["line_number"] < 1:
        r.reject("E_INVALID_NUMBER", "line_number", f"line_number must be at least 1, got {clean['line_number']}")
    try:
        bp, defaulted = parse_discount_bp(v.get("discount_rate"), s.max_discount_rate)
        clean["discount_bp"] = bp
        if defaulted:
            r.defaulted.append("discount_rate")
        elif v.get("discount_rate") is not None and str(v.get("discount_rate")).strip() != f"{bp / 10000:.2f}":
            r.normalised.append("discount_rate")
    except FieldError as exc:
        r.reject(exc.code, "discount_rate", exc.message)
        clean["discount_bp"] = None
    r.clean = clean
    return r


VALIDATORS = {"customers": validate_customer, "products": validate_product,
              "orders": validate_order, "order_items": validate_item}


def _mark_duplicates(rows: list[RecordResult], key: tuple[str, ...]) -> None:
    seen: dict[tuple, RecordResult] = {}
    for r in rows:
        if not r.valid:
            continue
        k = tuple(r.clean[c] for c in key)
        first = seen.get(k)
        if first is None:
            seen[k] = r
        elif first.clean == r.clean:
            r.reject("E_DUPLICATE_RECORD", None, f"exact duplicate of row {first.row_number}")
        else:
            r.reject("E_DUPLICATE_KEY", key[0], f"{'/'.join(key)} {'|'.join(map(str, k))} already used in row "
                     f"{first.row_number} with different values")


def _mark_unique(rows: list[RecordResult], column: str, code: str) -> None:
    seen: dict[str, int] = {}
    for r in rows:
        if not r.valid:
            continue
        value = r.clean[column]
        if value in seen:
            r.reject(code, column, f"{column} '{value}' already used in row {seen[value]}")
        else:
            seen[value] = r.row_number


def validate_dataset(extracts: dict[str, ExtractResult], s: Settings) -> DatasetValidation:
    results: dict[str, list[RecordResult]] = {}
    warnings: list[str] = []
    for spec in FILE_SPECS:
        ext = extracts[spec.entity]
        if ext.is_empty:
            warnings.append(f"{spec.filename}: no data rows")
        if ext.unexpected_columns:
            warnings.append(f"{spec.filename}: unexpected columns ignored: {', '.join(ext.unexpected_columns)}")
        results[spec.entity] = [VALIDATORS[spec.entity](row, s) for row in ext.rows]
        _mark_duplicates(results[spec.entity], spec.key)

    _mark_unique(results["customers"], "email", "E_DUPLICATE_EMAIL")
    _mark_unique(results["products"], "product_name", "E_DUPLICATE_NAME")

    raw_customer_ids = {r.key(("customer_id",)) for r in results["customers"]}
    customers = {r.clean["customer_id"]: r.clean for r in results["customers"] if r.valid}
    for r in results["orders"]:
        if not r.valid:
            continue
        cust = customers.get(r.clean["customer_id"])
        if cust is None:
            why = "was rejected" if r.clean["customer_id"] in raw_customer_ids else "does not exist"
            r.reject("E_FK_CUSTOMER", "customer_id", f"customer {r.clean['customer_id']} {why}")
        elif r.clean["order_date"] < cust["signup_date"]:
            r.reject("E_ORDER_BEFORE_SIGNUP", "order_date",
                     f"order_date {r.clean['order_date']} is before the customer's signup {cust['signup_date']}")

    raw_order_ids = {r.key(("order_id",)) for r in results["orders"]}
    raw_product_ids = {r.key(("product_id",)) for r in results["products"]}
    orders = {r.clean["order_id"] for r in results["orders"] if r.valid}
    products = {r.clean["product_id"] for r in results["products"] if r.valid}
    for r in results["order_items"]:
        if not r.valid:
            continue
        if r.clean["order_id"] not in orders:
            why = "was rejected" if r.clean["order_id"] in raw_order_ids else "does not exist"
            r.reject("E_FK_ORDER", "order_id", f"order {r.clean['order_id']} {why}")
        if r.clean["product_id"] not in products:
            why = "was rejected" if r.clean["product_id"] in raw_product_ids else "does not exist"
            r.reject("E_FK_PRODUCT", "product_id", f"product {r.clean['product_id']} {why}")

    lines = defaultdict(int)
    for r in results["order_items"]:
        if r.valid:
            lines[r.clean["order_id"]] += 1
    for r in results["orders"]:
        if r.valid and lines[r.clean["order_id"]] == 0:
            r.reject("E_ORDER_NO_ITEMS", None, f"order {r.clean['order_id']} has no valid order lines")
    return DatasetValidation(results, warnings)
