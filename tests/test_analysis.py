"""SQL results are checked against the Python oracle in data/expected/clean_expected.json."""

import pytest

from src.analysis import load_queries, parse_queries, run_all
from src.load import connect
from src.pipeline import run_etl
from src.reporting import build_insights


@pytest.fixture(scope="module")
def loaded(tmp_path_factory):
    from src.config import load_settings
    from src.logging_setup import setup_logging

    setup_logging(None)
    tmp = tmp_path_factory.mktemp("analysis")
    s = load_settings().with_overrides(db_path=tmp / "a.db", rejected_dir=tmp / "rej", processed_dir=tmp / "proc")
    assert run_etl(s).ok
    conn = connect(s.db_path)
    results = {r.query.name: r for r in run_all(conn)}
    yield conn, results
    conn.close()


def cents(value):
    return round(value * 100)


def test_query_files_parse():
    queries = load_queries()
    assert len(queries) == 25
    assert len([q for q in queries if q.name.startswith("q")]) == 20
    assert all(q.question and q.title and q.sql for q in queries)


def test_parser_rejects_empty_block(tmp_path):
    f = tmp_path / "x.sql"
    f.write_text("-- name: a\n-- title: t\n\n-- name: b\nSELECT 1;\n")
    with pytest.raises(ValueError):
        parse_queries(f)


def test_every_query_returns_rows(loaded):
    _, results = loaded
    assert all(r.rows for r in results.values())


def test_revenue_summary_matches_oracle(loaded, expected):
    s = loaded[1]["q01_revenue_summary"].as_dicts()[0]
    rev = expected["completed_revenue"]
    assert s["completed_orders"] == expected["completed_orders"]
    assert cents(s["gross_revenue"]) == rev["gross_cents"]
    assert cents(s["discounts_given"]) == rev["discount_cents"]
    assert cents(s["net_revenue"]) == rev["net_cents"]
    assert cents(s["gross_revenue"]) - cents(s["discounts_given"]) == cents(s["net_revenue"])


def test_monthly_revenue_matches_oracle(loaded, expected):
    rows = loaded[1]["q02_monthly_revenue"].as_dicts()
    assert {r["order_month"]: cents(r["net_revenue"]) for r in rows} == expected["net_cents_by_month"]


def test_category_revenue_matches_oracle(loaded, expected):
    rows = loaded[1]["q03_revenue_by_category"].as_dicts()
    assert {r["category"]: cents(r["net_revenue"]) for r in rows} == expected["net_cents_by_category"]
    assert abs(sum(r["revenue_share_pct"] for r in rows) - 100) < 0.5


def test_status_breakdown_matches_oracle(loaded, expected):
    rows = loaded[1]["q09_order_status"].as_dicts()
    assert {r["status"]: {"orders": r["orders"], "net_cents": cents(r["order_value"])} for r in rows} == \
        expected["orders_by_status"]


def test_customers_without_orders(loaded, expected):
    assert len(loaded[1]["q11_customers_without_orders"].rows) == expected["customers_without_orders"]


def test_cancelled_orders_are_not_revenue(loaded):
    conn, results = loaded
    total = conn.execute("SELECT SUM(net_cents) FROM v_order_lines").fetchone()[0]
    sales = conn.execute("SELECT SUM(net_cents) FROM v_sales").fetchone()[0]
    assert sales < total
    assert cents(results["q01_revenue_summary"].rows[0][4]) == sales


def test_top_lists_are_sorted_and_limited(loaded):
    rows = loaded[1]["q04_top_products_revenue"].as_dicts()
    assert len(rows) == 10 and rows == sorted(rows, key=lambda r: -r["net_revenue"])
    rows = loaded[1]["q06_top_customers"].as_dicts()
    assert len(rows) == 10 and rows == sorted(rows, key=lambda r: -r["lifetime_value"])


def test_cumulative_revenue_ends_at_total(loaded, expected):
    rows = loaded[1]["a01_cumulative_revenue"].as_dicts()
    assert cents(rows[-1]["cumulative_revenue"]) == expected["completed_revenue"]["net_cents"]


def test_value_tiers_cover_all_revenue(loaded):
    rows = loaded[1]["a04_customer_value_tiers"].as_dicts()
    assert abs(sum(r["revenue_share_pct"] for r in rows) - 100) < 0.5
    assert rows[0]["net_revenue"] >= rows[-1]["net_revenue"]


def test_repeat_segments_add_up(loaded, expected):
    rows = loaded[1]["q12_repeat_customers"].as_dicts()
    assert sum(r["completed_orders"] for r in rows) == expected["completed_orders"]


def test_every_query_gets_an_insight(loaded):
    insights = build_insights(loaded[1])
    assert set(insights) == set(loaded[1])
    assert all(len(text) > 20 for text in insights.values())
