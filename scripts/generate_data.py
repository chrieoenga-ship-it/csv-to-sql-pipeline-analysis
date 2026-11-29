"""Generate the synthetic retail dataset (deterministic: same seed, same files).

Outputs
  data/raw/            clean source files. Every row is valid, but values arrive in
                       realistic mixed formats (date formats, case, spacing, currency
                       symbols, decimal commas, "10%" discounts, status/payment aliases).
  data/quality_test/   the same rows plus a block of deliberately invalid rows
                       appended to each file.
  data/expected/       the test oracle, computed here in plain Python from the
                       canonical values (independently of the pipeline):
                         clean_expected.json        counts and money totals
                         quality_test_manifest.csv  every injected row and the exact
                                                    error codes it must be rejected with

All people, emails and companies are fictional. Emails use the reserved
example.com / example.org / example.net domains.

Usage: python scripts/generate_data.py [--seed 2025]
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

FIRST = ["Amara", "Lucas", "Sofia", "Noah", "Emma", "Liam", "Chloe", "Hugo", "Mia", "Leo", "Ines", "Jonas",
         "Clara", "Mateo", "Lea", "Felix", "Nora", "Elias", "Zoe", "Oscar", "Wanjiru", "Kamau", "Achieng",
         "Otieno", "Aoife", "Cian", "Giulia", "Marco", "Lotte", "Daan", "Beatriz", "Tiago", "Grace", "Ethan",
         "Hannah", "Samuel", "Elena", "Pablo", "Julia", "Max"]
LAST = ["Martin", "Bernard", "Dubois", "Muller", "Schmidt", "Rossi", "Russo", "Garcia", "Lopez", "Silva",
        "Santos", "Murphy", "Kelly", "Smith", "Jones", "Brown", "Janssens", "Peeters", "Visser", "Bakker",
        "Mwangi", "Odhiambo", "Kariuki", "Njoroge", "Fischer", "Weber", "Moreau", "Laurent", "Ferrari",
        "Romano", "Costa", "Walsh", "Taylor", "Wilson", "Navarro", "Meyer"]
COUNTRIES = {  # code: (weight, cities)
    "FR": (22, ["Paris", "Lyon", "Toulouse", "Nantes"]), "DE": (16, ["Berlin", "Munich", "Hamburg"]),
    "GB": (14, ["London", "Manchester", "Leeds"]), "BE": (8, ["Brussels", "Antwerp", "Ghent"]),
    "NL": (8, ["Amsterdam", "Utrecht", "Rotterdam"]), "ES": (8, ["Madrid", "Barcelona", "Valencia"]),
    "IT": (7, ["Milan", "Rome", "Turin"]), "IE": (5, ["Dublin", "Cork"]), "PT": (4, ["Lisbon", "Porto"]),
    "KE": (5, ["Nairobi", "Mombasa", "Kisumu"]), "US": (3, ["New York", "Boston", "Chicago"]),
}
CATALOGUE = {
    "Electronics": [("Wireless Earbuds", 59.90), ("Bluetooth Speaker", 79.00), ("USB-C Charger 65W", 34.90),
                    ("Noise-Cancelling Headphones", 219.00), ("4K Action Camera", 289.00),
                    ("Mechanical Keyboard", 119.00)],
    "Home & Kitchen": [("Chef's Knife 20cm", 64.50), ("Cast Iron Skillet", 42.00), ("French Press 1L", 29.90),
                       ("Electric Kettle", 49.00), ("Stand Mixer", 349.00), ("Linen Tea Towels (3)", 18.50)],
    "Sports & Outdoors": [("Yoga Mat", 32.00), ("Trail Running Shoes", 129.00), ("Insulated Bottle 750ml", 24.90),
                          ("Camping Hammock", 54.00), ("Adjustable Dumbbells", 189.00), ("Cycling Gloves", 22.50)],
    "Beauty & Personal Care": [("Vitamin C Serum", 27.90), ("Electric Toothbrush", 89.00),
                               ("Hair Dryer Ionic", 74.00), ("Shea Body Butter", 14.90),
                               ("Beard Trimmer", 49.90), ("SPF 50 Sunscreen", 16.50)],
    "Books": [("Practical SQL Handbook", 39.90), ("Data Storytelling Guide", 29.00), ("Python for Analysts", 44.00),
              ("Cookbook: Weeknight Meals", 24.00), ("Field Guide to Birds", 19.90), ("Atlas of Travel", 34.50)],
    "Toys & Games": [("Wooden Building Blocks", 36.00), ("Strategy Board Game", 44.90), ("1000-Piece Puzzle", 19.90),
                     ("Remote Control Car", 69.00), ("Science Kit for Kids", 39.00), ("Plush Elephant", 21.50)],
}
STATUS_WEIGHTS = {"completed": 80, "pending": 6, "cancelled": 9, "refunded": 5}
PAYMENT_WEIGHTS = {"card": 55, "paypal": 25, "bank_transfer": 12, "cash_on_delivery": 8}
MONTH_WEIGHTS = [7, 6, 7, 7, 8, 8, 7, 7, 8, 9, 13, 15]  # 2025, Nov/Dec peak
DISCOUNTS = [0] * 14 + [500] * 3 + [1000] * 3 + [1500] * 2 + [2000]  # basis points

STATUS_VARIANTS = {"completed": ["Completed", "COMPLETED", "complete"], "cancelled": ["Canceled", "CANCELLED"],
                   "refunded": ["Refunded", "refund"], "pending": ["Pending", " pending "]}
PAYMENT_VARIANTS = {"card": ["Credit Card", "debit card", "CARD"], "paypal": ["PayPal", "Pay Pal"],
                    "bank_transfer": ["Bank Transfer", "transfer"], "cash_on_delivery": ["COD", "Cash on Delivery"]}


def money(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def line_net(qty: int, price_cents: int, bp: int) -> tuple[int, int, int]:
    gross = qty * price_cents
    disc = (gross * bp + 5000) // 10000  # half-up to the cent, as documented
    return gross, disc, gross - disc


class Variants:
    """Applies realistic formatting variation to roughly `rate` of the values."""

    def __init__(self, rng: random.Random, rate: float = 0.12):
        self.rng, self.rate = rng, rate

    def hit(self) -> bool:
        return self.rng.random() < self.rate

    def date(self, d: date) -> str:
        if not self.hit():
            return d.isoformat()
        return self.rng.choice([d.strftime("%d/%m/%Y"), d.strftime("%Y/%m/%d"), d.strftime("%d %b %Y"),
                                d.strftime("%d-%m-%Y")])

    def name(self, s: str) -> str:
        if not self.hit():
            return s
        return self.rng.choice([s.lower(), s.upper(), f"  {s} "])

    def email(self, s: str) -> str:
        return self.rng.choice([s.upper(), f" {s}", s.title()]) if self.hit() else s

    def country(self, s: str) -> str:
        return self.rng.choice([s.lower(), f" {s} "]) if self.hit() else s

    def price(self, cents: int) -> str:
        text = money(cents)
        if not self.hit():
            return text
        return self.rng.choice([f"€{text}", text.replace(".", ","), f" {text} ", f"{text} €"])

    def discount(self, bp: int) -> str:
        if bp == 0:
            return self.rng.choice(["", "", "0", "0.00"])
        rate = bp / 10000
        if not self.hit():
            return f"{rate:.2f}"
        return self.rng.choice([f"{bp // 100}%", f"{rate:.2f}".replace(".", ","), f"{rate:g}"])

    def choice(self, value: str, variants: dict) -> str:
        return self.rng.choice(variants[value]) if self.hit() else value

    def category(self, s: str) -> str:
        return self.rng.choice([s.lower(), s.replace("&", "and"), s.upper()]) if self.hit() else s


def weighted(rng: random.Random, weights: dict):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def build_canonical(seed: int):
    rng = random.Random(seed)
    customers, products, orders, items = [], [], [], []
    used_emails = set()
    codes = list(COUNTRIES)
    for i in range(1, 151):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        domain = rng.choice(["example.com", "example.org", "example.net"])
        local = f"{first}.{last}".lower().replace(" ", "")
        email = f"{local}@{domain}"
        n = 2
        while email in used_emails:
            email, n = f"{local}{n}@{domain}", n + 1
        used_emails.add(email)
        country = rng.choices(codes, weights=[COUNTRIES[c][0] for c in codes])[0]
        city = rng.choice(COUNTRIES[country][1]) if rng.random() > 0.07 else None  # some cities not given
        signup = date(2023, 1, 1) + timedelta(days=rng.randrange(0, 1034))  # up to 2025-10-31
        customers.append({"customer_id": f"C{i:04d}", "first_name": first, "last_name": last, "email": email,
                          "city": city, "country": country, "signup_date": signup})
    pid = 1
    for category, rows in CATALOGUE.items():
        for name, price in rows:
            products.append({"product_id": f"P{pid:03d}", "product_name": name, "category": category,
                             "unit_price_cents": round(price * 100)})
            pid += 1

    # 15 customers never order (the "no orders" business question needs some)
    buyers = [c for c in customers]
    rng.shuffle(buyers)
    non_buyers = {c["customer_id"] for c in buyers[:15]}
    buyers = [c for c in customers if c["customer_id"] not in non_buyers]
    # a skewed purchase frequency: some loyal customers order much more often
    freq = {c["customer_id"]: rng.choice([1, 1, 2, 2, 3, 5, 8]) for c in buyers}
    popularity = {p["product_id"]: rng.uniform(0.4, 2.5) for p in products}

    dated = []
    for month, weight in enumerate(MONTH_WEIGHTS, start=1):
        for _ in range(weight * 10):
            start = date(2025, month, 1)
            end = date(2025 + month // 12, month % 12 + 1, 1)
            dated.append(start + timedelta(days=rng.randrange((end - start).days)))
    dated.sort()
    oid = 1
    for d in dated:
        eligible = [c for c in buyers if c["signup_date"] <= d]
        cust = rng.choices(eligible, weights=[freq[c["customer_id"]] for c in eligible])[0]
        order = {"order_id": f"O{oid:05d}", "customer_id": cust["customer_id"], "order_date": d,
                 "status": weighted(rng, STATUS_WEIGHTS), "payment_method": weighted(rng, PAYMENT_WEIGHTS)}
        orders.append(order)
        n_lines = rng.choices([1, 2, 3, 4], weights=[48, 32, 15, 5])[0]
        chosen = rng.choices(products, weights=[popularity[p["product_id"]] for p in products], k=n_lines)
        seen = set()
        line = 1
        for p in chosen:
            if p["product_id"] in seen:
                continue
            seen.add(p["product_id"])
            qty = rng.choices([1, 2, 3, 4, 6], weights=[62, 22, 9, 5, 2])[0]
            items.append({"order_id": order["order_id"], "line_number": line, "product_id": p["product_id"],
                          "quantity": qty, "unit_price_cents": p["unit_price_cents"],
                          "discount_bp": rng.choice(DISCOUNTS)})
            line += 1
        oid += 1
    return customers, products, orders, items


HEADERS = {
    "customers": ["customer_id", "first_name", "last_name", "email", "city", "country", "signup_date"],
    "products": ["product_id", "product_name", "category", "unit_price"],
    "orders": ["order_id", "customer_id", "order_date", "status", "payment_method"],
    "order_items": ["order_id", "line_number", "product_id", "quantity", "unit_price", "discount_rate"],
}


def render_raw(customers, products, orders, items, v: Variants) -> dict[str, list[list[str]]]:
    return {
        "customers": [[c["customer_id"], v.name(c["first_name"]), v.name(c["last_name"]), v.email(c["email"]),
                       v.name(c["city"]) if c["city"] else "", v.country(c["country"]), v.date(c["signup_date"])]
                      for c in customers],
        "products": [[p["product_id"], p["product_name"], v.category(p["category"]), v.price(p["unit_price_cents"])]
                     for p in products],
        "orders": [[o["order_id"], o["customer_id"], v.date(o["order_date"]), v.choice(o["status"], STATUS_VARIANTS),
                    v.choice(o["payment_method"], PAYMENT_VARIANTS)] for o in orders],
        "order_items": [[i["order_id"], str(i["line_number"]), i["product_id"], str(i["quantity"]),
                         v.price(i["unit_price_cents"]), v.discount(i["discount_bp"])] for i in items],
    }


def injected_rows(customers, orders, items):
    """Invalid rows for data/quality_test. Each: (entity, row values, expected codes, reason)."""
    c = {x["customer_id"]: x for x in customers}
    late = next(x for x in customers if x["signup_date"] >= date(2024, 6, 1)
                and any(o["customer_id"] == x["customer_id"] for o in orders))
    before_signup = (late["signup_date"] - timedelta(days=3)).isoformat()
    first_order, first_item = orders[9], next(i for i in items if i["order_id"] == orders[19]["order_id"])
    dup_c = c["C0005"]
    E = "E_"
    rows = [
        # customers
        ("customers", ["C0151", "Ana", "Pereira", "", "Lisbon", "PT", "2024-03-02"], ["E_MISSING_VALUE"],
         "missing email"),
        ("customers", ["C0152", "Tom", "Hale", "tom.hale@", "Leeds", "GB", "2024-04-10"], ["E_INVALID_EMAIL"],
         "invalid email"),
        ("customers", ["C0153", "Rita", "Okafor", "rita.okafor@example.com", "Lagos", "XX", "2024-05-01"],
         ["E_INVALID_COUNTRY"], "invalid country code"),
        ("customers", ["C0154", "Ben", "Carter", "ben.carter@example.org", "Boston", "US", "2031-01-15"],
         ["E_FUTURE_DATE"], "signup date in the future"),
        ("customers", ["C0155", "Ivy", "Lamb", "ivy.lamb@example.net", "Cork", "IE", "31/02/2025"],
         ["E_INVALID_DATE"], "impossible date"),
        ("customers", ["C0156", "", "Novak", "j.novak@example.com", "Berlin", "DE", "2024-02-02"],
         ["E_MISSING_VALUE"], "missing first name"),
        ("customers", ["CUST157", "Omar", "Haddad", "omar.haddad@example.com", "Paris", "FR", "2024-06-06"],
         ["E_INVALID_ID"], "badly formatted customer id"),
        ("customers", [dup_c["customer_id"], dup_c["first_name"], dup_c["last_name"], dup_c["email"],
                       dup_c["city"] or "", dup_c["country"], dup_c["signup_date"].isoformat()],
         ["E_DUPLICATE_RECORD"], "exact duplicate of an existing customer"),
        ("customers", ["C0010", "Different", "Person", "different.person@example.com", "Rome", "IT", "2024-01-20"],
         ["E_DUPLICATE_KEY"], "customer id reused with different values"),
        ("customers", ["C0158", "Eva", "Lind", c["C0003"]["email"], "Ghent", "BE", "2024-07-07"],
         ["E_DUPLICATE_EMAIL"], "email already used by another customer"),
        ("customers", ["C0159", "Max", "Rhee", "max.rhee@example.com", "Porto", "PT", "2024-08-08", "EXTRA"],
         ["E_MALFORMED_ROW"], "row has one value too many"),
        # products
        ("products", ["P037", "Desk Lamp", "Home & Kitchen", "-5.00"], ["E_INVALID_PRICE"], "negative price"),
        ("products", ["P038", "Phone Stand", "Electronics", "0"], ["E_INVALID_PRICE"], "zero price"),
        ("products", ["P039", "Garden Hose", "Garden", "25.00"], ["E_INVALID_CATEGORY"], "unknown category"),
        ("products", ["P040", "Wireless Earbuds", "Electronics", "61.00"], ["E_DUPLICATE_NAME"],
         "product name already used"),
        ("products", ["P041", "Travel Mug", "Home & Kitchen", "abc"], ["E_INVALID_NUMBER"], "price is not a number"),
        ("products", ["P042", "Rowing Machine", "Sports & Outdoors", "7500.00"], ["E_INVALID_PRICE"],
         "price above the configured maximum"),
        ("products", ["PRD-43", "Puzzle Box", "Toys & Games", "15.00"], ["E_INVALID_ID"], "badly formatted product id"),
        # orders (each invalid order also has one line below, which must cascade-reject)
        ("orders", ["O09001", "C9999", "2025-05-05", "completed", "card"], ["E_FK_CUSTOMER"], "unknown customer"),
        ("orders", ["O09002", "C0151", "2025-05-06", "completed", "card"], ["E_FK_CUSTOMER"],
         "customer was rejected (missing email)"),
        ("orders", ["O09003", "C0001", "2025-05-07", "shipped", "card"], ["E_INVALID_STATUS"], "unknown status"),
        ("orders", ["O09004", "C0001", "2025-05-08", "completed", "crypto"], ["E_INVALID_PAYMENT_METHOD"],
         "unknown payment method"),
        ("orders", ["O09005", "C0001", "2030-01-10", "pending", "card"], ["E_FUTURE_DATE"], "order date in the future"),
        ("orders", ["O09006", late["customer_id"], before_signup, "completed", "paypal"], ["E_ORDER_BEFORE_SIGNUP"],
         "order placed before the customer signed up"),
        ("orders", ["O09007", "C0001", "2022-12-31", "completed", "card"], ["E_DATE_OUT_OF_RANGE"],
         "order date before the data range"),
        ("orders", ["O09008", "C0001", "2025-06-01", "", "card"], ["E_MISSING_VALUE"], "missing status"),
        ("orders", ["O09009", "C0001", "2025-06-02", "completed", "card"], ["E_ORDER_NO_ITEMS"],
         "order with no order lines"),
        ("orders", ["O09010", "C0002", "2025-06-03", "completed", "card"], ["E_ORDER_NO_ITEMS"],
         "all of its lines are invalid"),
        ("orders", [first_order["order_id"], first_order["customer_id"], first_order["order_date"].isoformat(),
                    first_order["status"], first_order["payment_method"]], ["E_DUPLICATE_RECORD"],
         "exact duplicate of an existing order"),
        # order lines: cascades from the invalid orders above
        *[("order_items", [oid, "1", "P001", "1", "59.90", ""], ["E_FK_ORDER"], f"parent order {oid} was rejected")
          for oid in ["O09001", "O09002", "O09003", "O09004", "O09005", "O09006", "O09007", "O09008"]],
        ("order_items", ["O99999", "1", "P001", "1", "59.90", ""], ["E_FK_ORDER"], "unknown order"),
        # order lines with field errors, all on O09010 (which is then left with no valid line)
        ("order_items", ["O09010", "1", "P002", "0", "79.00", ""], ["E_INVALID_QUANTITY"], "quantity zero"),
        ("order_items", ["O09010", "2", "P002", "250", "79.00", ""], ["E_INVALID_QUANTITY"], "quantity above maximum"),
        ("order_items", ["O09010", "3", "P002", "1.5", "79.00", ""], ["E_INVALID_QUANTITY"], "fractional quantity"),
        ("order_items", ["O09010", "4", "P002", "1", "79.00", "75%"], ["E_INVALID_DISCOUNT"], "discount above 50 %"),
        ("order_items", ["O09010", "5", "P002", "1", "79.00", "1.5"], ["E_INVALID_DISCOUNT"], "ambiguous discount"),
        ("order_items", ["O09010", "6", "P002", "1", "", ""], ["E_MISSING_VALUE"], "missing unit price"),
        ("order_items", ["O09010", "7", "P999", "1", "10.00", ""], ["E_FK_PRODUCT"], "unknown product"),
        ("order_items", ["O09010", "8", "P037", "1", "10.00", ""], ["E_FK_PRODUCT"],
         "product was rejected (negative price)"),
        ("order_items", ["O09010", "9", "P003", "x", "34.90", ""], ["E_INVALID_NUMBER"], "quantity is not a number"),
        # duplicates of clean lines
        ("order_items", [first_item["order_id"], str(first_item["line_number"]), first_item["product_id"],
                         str(first_item["quantity"]), money(first_item["unit_price_cents"]),
                         f"{first_item['discount_bp'] / 10000:.2f}"], ["E_DUPLICATE_RECORD"],
         "exact duplicate of an existing order line"),
        ("order_items", [first_item["order_id"], str(first_item["line_number"]), "P036", "9", "21.50", ""],
         ["E_DUPLICATE_KEY"], "order line key reused with different values"),
    ]
    assert all(code.startswith(E) for _, _, codes, _ in rows for code in codes)
    return rows


def expected_totals(customers, products, orders, items) -> dict:
    status_of = {o["order_id"]: o["status"] for o in orders}
    cat_of = {p["product_id"]: p["category"] for p in products}
    by_status = defaultdict(lambda: {"orders": 0, "net_cents": 0})
    order_net = defaultdict(int)
    gross = disc = net = 0
    by_cat = Counter()
    by_month = Counter()
    month_of = {o["order_id"]: o["order_date"].strftime("%Y-%m") for o in orders}
    for i in items:
        g, d, n = line_net(i["quantity"], i["unit_price_cents"], i["discount_bp"])
        order_net[i["order_id"]] += n
        if status_of[i["order_id"]] == "completed":
            gross, disc, net = gross + g, disc + d, net + n
            by_cat[cat_of[i["product_id"]]] += n
            by_month[month_of[i["order_id"]]] += n
    for o in orders:
        by_status[o["status"]]["orders"] += 1
        by_status[o["status"]]["net_cents"] += order_net[o["order_id"]]
    completed = [o for o in orders if o["status"] == "completed"]
    buyers = {o["customer_id"] for o in orders}
    return {
        "counts": {"customers": len(customers), "products": len(products), "orders": len(orders),
                   "order_items": len(items)},
        "customers_without_orders": len(customers) - len(buyers),
        "completed_orders": len(completed),
        "completed_revenue": {"gross_cents": gross, "discount_cents": disc, "net_cents": net},
        "average_completed_order_value_cents": round(net / len(completed)),
        "orders_by_status": dict(sorted(by_status.items())),
        "net_cents_by_category": dict(sorted(by_cat.items())),
        "net_cents_by_month": dict(sorted(by_month.items())),
        "rounding": "line discount = (gross * bp + 5000) // 10000 (half-up to the cent)",
    }


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=2025)
    args = parser.parse_args()

    customers, products, orders, items = build_canonical(args.seed)
    raw = render_raw(customers, products, orders, items, Variants(random.Random(args.seed + 1)))
    for entity, rows in raw.items():
        write_csv(DATA / "raw" / f"{entity}.csv", HEADERS[entity], rows)

    manifest = []
    quality = {e: [list(r) for r in rows] for e, rows in raw.items()}
    for entity, values, codes, reason in injected_rows(customers, orders, items):
        quality[entity].append(values)
        key_cols = 2 if entity == "order_items" else 1
        manifest.append({"entity": entity, "source_row": len(quality[entity]),
                         "record_key": "|".join(values[:key_cols]), "expected_codes": ";".join(codes),
                         "reason": reason})
    for entity, rows in quality.items():
        write_csv(DATA / "quality_test" / f"{entity}.csv", HEADERS[entity], rows)
    write_csv(DATA / "expected" / "quality_test_manifest.csv",
              ["entity", "source_row", "record_key", "expected_codes", "reason"],
              [[m[k] for k in ("entity", "source_row", "record_key", "expected_codes", "reason")] for m in manifest])

    expected = expected_totals(customers, products, orders, items)
    expected["seed"] = args.seed
    expected["quality_test_injected_rows"] = len(manifest)
    (DATA / "expected").mkdir(parents=True, exist_ok=True)
    (DATA / "expected" / "clean_expected.json").write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")
    print(f"customers={len(customers)} products={len(products)} orders={len(orders)} items={len(items)} "
          f"injected_invalid_rows={len(manifest)}")


if __name__ == "__main__":
    main()
