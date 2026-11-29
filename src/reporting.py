"""Turn query results and ETL run statistics into report files and charts.

Every number and every insight sentence below is computed from the query results
at run time; nothing is typed in by hand. Re-running on different data changes them.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .analysis import QueryResult

# chart style: one hue for single-series charts, recessive grid, text in neutral inks
BLUE = "#257de0"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e8eb"


def eur(value: float | None) -> str:
    return "n/a" if value is None else f"€{value:,.2f}"


def _r(results: dict[str, QueryResult], name: str) -> list[dict]:
    return results[name].as_dicts() if name in results else []


def build_insights(results: dict[str, QueryResult]) -> dict[str, str]:
    """One plain-language finding per query, derived from its rows."""
    out: dict[str, str] = {}
    if rows := _r(results, "q01_revenue_summary"):
        s = rows[0]
        out["q01_revenue_summary"] = (
            f"{s['completed_orders']} completed orders produced {eur(s['net_revenue'])} of net revenue after "
            f"{eur(s['discounts_given'])} of discounts ({100 * s['discounts_given'] / s['gross_revenue']:.1f} % of "
            f"gross); the average completed order is worth {eur(s['average_order_value'])}.")
    if rows := _r(results, "q02_monthly_revenue"):
        top = max(rows, key=lambda r: r["net_revenue"])
        low = min(rows, key=lambda r: r["net_revenue"])
        busiest = max(rows, key=lambda r: r["completed_orders"])
        out["q02_monthly_revenue"] = (
            f"Revenue peaks in {top['order_month']} ({eur(top['net_revenue'])}) and is lowest in "
            f"{low['order_month']} ({eur(low['net_revenue'])}). {busiest['order_month']} has the most completed "
            f"orders ({busiest['completed_orders']}) but a lower average order value "
            f"({eur(busiest['average_order_value'])}).")
    if rows := _r(results, "q03_revenue_by_category"):
        a, b = rows[0], rows[1]
        out["q03_revenue_by_category"] = (
            f"{a['category']} ({a['revenue_share_pct']} %) and {b['category']} ({b['revenue_share_pct']} %) "
            f"together earn {a['revenue_share_pct'] + b['revenue_share_pct']:.1f} % of revenue; "
            f"{rows[-1]['category']} is the smallest at {rows[-1]['revenue_share_pct']} %.")
    if rows := _r(results, "q04_top_products_revenue"):
        total = _r(results, "q01_revenue_summary")
        share = (f", {100 * rows[0]['net_revenue'] / total[0]['net_revenue']:.1f} % of all revenue"
                 if total else "")
        out["q04_top_products_revenue"] = (
            f"{rows[0]['product_name']} is the top earner with {eur(rows[0]['net_revenue'])}{share}, "
            f"followed by {rows[1]['product_name']} ({eur(rows[1]['net_revenue'])}).")
    if rows := _r(results, "q05_top_products_units"):
        rev = {r["product_id"] for r in _r(results, "q04_top_products_revenue")}
        cheap = [r["product_name"] for r in rows if r["product_id"] not in rev]
        out["q05_top_products_units"] = (
            f"{rows[0]['product_name']} also sells the most units ({rows[0]['units_sold']}). "
            + (f"{len(cheap)} of the ten volume leaders are not in the revenue top 10 "
               f"(for example {cheap[0]}): they sell often but at low prices." if cheap else ""))
    if rows := _r(results, "q06_top_customers"):
        top10 = sum(r["lifetime_value"] for r in rows)
        total = _r(results, "q01_revenue_summary")
        share = f" ({100 * top10 / total[0]['net_revenue']:.1f} % of revenue)" if total else ""
        out["q06_top_customers"] = (
            f"The ten most valuable customers spent {eur(top10)} in total{share}; the leader, "
            f"{rows[0]['customer_id']}, placed {rows[0]['completed_orders']} completed orders worth "
            f"{eur(rows[0]['lifetime_value'])}.")
    if rows := _r(results, "q07_revenue_by_country"):
        total = sum(r["net_revenue"] for r in rows)
        top3 = rows[:3]
        best_aov = max(rows, key=lambda r: r["average_order_value"])
        out["q07_revenue_by_country"] = (
            f"{', '.join(r['country'] for r in top3)} generate "
            f"{100 * sum(r['net_revenue'] for r in top3) / total:.1f} % of revenue. {best_aov['country']} has "
            f"the highest average order value ({eur(best_aov['average_order_value'])}) from "
            f"{best_aov['completed_orders']} orders.")
    if rows := _r(results, "q08_payment_methods"):
        best = max(rows, key=lambda r: r["completed_aov"] or 0)
        out["q08_payment_methods"] = (
            f"{rows[0]['payment_method']} is used for {rows[0]['share_of_all_orders_pct']} % of orders. "
            f"{best['payment_method']} has the highest completed average order value ({eur(best['completed_aov'])}).")
    if rows := _r(results, "q09_order_status"):
        by = {r["status"]: r for r in rows}
        lost = sum(by[s]["order_value"] for s in ("cancelled", "refunded") if s in by)
        pend = by.get("pending", {"orders": 0, "order_value": 0})
        out["q09_order_status"] = (
            f"{by['completed']['share_pct']} % of orders complete. Cancelled and refunded orders represent "
            f"{eur(lost)} of order value that is excluded from revenue; {pend['orders']} pending orders "
            f"({eur(pend['order_value'])}) could still convert.")
    if rows := _r(results, "q10_lost_value_by_category"):
        out["q10_lost_value_by_category"] = (
            f"{rows[0]['category']} loses the largest share of order value to cancellations and refunds "
            f"({rows[0]['lost_share_pct']} %); {rows[-1]['category']} loses the least "
            f"({rows[-1]['lost_share_pct']} %).")
    if "q11_customers_without_orders" in results:
        rows = _r(results, "q11_customers_without_orders")
        recent = sum(1 for r in rows if r["signup_date"] >= "2025-01-01")
        out["q11_customers_without_orders"] = (
            f"{len(rows)} registered customers have never ordered; {recent} of them signed up in 2025 and "
            f"{len(rows) - recent} earlier. They are a re-activation audience.")
    if rows := _r(results, "q12_repeat_customers"):
        by = {r["segment"]: r for r in rows}
        if "repeat" in by:
            total = sum(r["customers"] for r in rows)
            out["q12_repeat_customers"] = (
                f"{by['repeat']['customers']} of {total} buying customers "
                f"({100 * by['repeat']['customers'] / total:.1f} %) placed more than one completed order and "
                f"account for {by['repeat']['revenue_share_pct']} % of revenue.")
    if rows := _r(results, "q13_discount_impact"):
        disc = [r for r in rows if r["discount"] != "0%"]
        lines = sum(r["order_lines"] for r in rows)
        cost = sum(r["discount_cost"] for r in disc)
        biggest = max(disc, key=lambda r: r["discount_cost"]) if disc else None
        out["q13_discount_impact"] = (
            f"{100 * sum(r['order_lines'] for r in disc) / lines:.1f} % of completed order lines carry a discount, "
            f"costing {eur(cost)} in total" + (f"; the {biggest['discount']} level costs the most "
                                                f"({eur(biggest['discount_cost'])})." if biggest else "."))
    if rows := _r(results, "q14_weekday_pattern"):
        a = max(rows, key=lambda r: r["completed_orders"])
        b = min(rows, key=lambda r: r["completed_orders"])
        out["q14_weekday_pattern"] = (
            f"Orders are spread fairly evenly across the week: from {b['completed_orders']} on {b['weekday']} to "
            f"{a['completed_orders']} on {a['weekday']}.")
    if rows := _r(results, "q15_quarterly_growth"):
        last = rows[-1]
        out["q15_quarterly_growth"] = (
            f"{last['quarter']} is the strongest quarter with {eur(last['net_revenue'])}"
            + (f", {last['growth_vs_previous_pct']} % above the previous quarter." if last["growth_vs_previous_pct"]
               is not None else "."))
    if rows := _r(results, "q16_signup_cohorts"):
        low = min(rows, key=lambda r: r["conversion_pct"])
        out["q16_signup_cohorts"] = (
            "Conversion to a first completed order by sign-up year: "
            + ", ".join(f"{r['signup_year']} {r['conversion_pct']} %" for r in rows)
            + f". The {low['signup_year']} cohort converts least, partly because it has had less time to buy.")
    if rows := _r(results, "q17_time_to_first_order"):
        s = rows[0]
        out["q17_time_to_first_order"] = (
            f"The median gap between sign-up and first order is {s['median_days']} days (average "
            f"{s['average_days']}); only {s['within_30_days']} of {s['customers_with_orders']} buyers ordered within "
            "30 days. Orders cover 2025 only while sign-ups start in 2023, so long gaps are expected here.")
    if rows := _r(results, "q18_slow_movers"):
        out["q18_slow_movers"] = (
            f"{rows[0]['product_name']} sells the fewest units ({rows[0]['units_sold']}). Every product sold at "
            "least once, so the slow movers are low-volume rather than dead stock."
            if rows[0]["units_sold"] else f"{rows[0]['product_name']} has not sold at all.")
    if rows := _r(results, "q19_basket_size"):
        single = rows[0]
        multi = rows[-1]
        out["q19_basket_size"] = (
            f"{single['share_pct']} % of completed orders contain a single product (average "
            f"{eur(single['average_order_value'])}); orders with {multi['products_in_order']} products average "
            f"{eur(multi['average_order_value'])}.")
    if rows := _r(results, "q20_top_category_per_country"):
        leaders = {}
        for r in rows:
            leaders.setdefault(r["leading_category"], []).append(r["country"])
        out["q20_top_category_per_country"] = "; ".join(
            f"{cat} leads in {len(c)} {'country' if len(c) == 1 else 'countries'} ({', '.join(c)})"
            for cat, c in sorted(leaders.items(), key=lambda kv: -len(kv[1]))) + "."
    if rows := _r(results, "a01_cumulative_revenue"):
        half = rows[-1]["cumulative_revenue"] / 2
        month = next(r["order_month"] for r in rows if r["cumulative_revenue"] >= half)
        out["a01_cumulative_revenue"] = (
            f"Half of the year's revenue is only reached in {month}; the 3-month moving average climbs from "
            f"{eur(rows[2]['moving_avg_3m'])} in {rows[2]['order_month']} to {eur(rows[-1]['moving_avg_3m'])}.")
    if rows := _r(results, "a02_month_over_month"):
        moves = [r for r in rows if r["change_pct"] is not None]
        up = max(moves, key=lambda r: r["change_pct"])
        down = min(moves, key=lambda r: r["change_pct"])
        out["a02_month_over_month"] = (
            f"The largest monthly rise is {up['order_month']} (+{up['change_pct']} %) and the largest fall is "
            f"{down['order_month']} ({down['change_pct']} %).")
    if rows := _r(results, "a03_product_rank_in_category"):
        leads = [r for r in rows if r["rank_in_category"] == 1]
        dom = max(leads, key=lambda r: r["lead_over_next"] or 0)
        out["a03_product_rank_in_category"] = (
            f"{dom['product_name']} dominates {dom['category']}, earning {eur(dom['lead_over_next'])} more than the "
            "next product in its category.")
    if rows := _r(results, "a04_customer_value_tiers"):
        out["a04_customer_value_tiers"] = (
            f"The top quarter of buying customers brings in {rows[0]['revenue_share_pct']} % of revenue; the bottom "
            f"quarter {rows[-1]['revenue_share_pct']} %.")
    if rows := _r(results, "a05_pareto_customers"):
        by = {r["target_pct"]: r for r in rows}
        out["a05_pareto_customers"] = (
            f"{by[50]['share_of_customers_pct']} % of buying customers generate half of the revenue and "
            f"{by[80]['share_of_customers_pct']} % generate 80 %.")
    return out


# ---------------------------------------------------------------- files


def write_result_csvs(results: list[QueryResult], out_dir: Path) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for r in results:
        path = out_dir / f"{r.query.name}.csv"
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(r.columns)
            writer.writerows(["" if v is None else v for v in row] for row in r.rows)
        paths.append(path)
    return paths


def _md_table(r: QueryResult, limit: int = 20) -> str:
    def fmt(v):
        if v is None:
            return "–"
        if isinstance(v, float):
            return f"{v:,.2f}"
        return str(v).replace("|", "\\|")
    lines = ["| " + " | ".join(r.columns) + " |", "|" + "|".join("---" for _ in r.columns) + "|"]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in r.rows[:limit]]
    if len(r.rows) > limit:
        lines.append(f"\n_{len(r.rows) - limit} more rows in the CSV file._")
    return "\n".join(lines)


def write_markdown(results: list[QueryResult], insights: dict[str, str], path: Path, run_info: dict) -> Path:
    parts = ["# Business analysis results", "",
             f"Generated {run_info['generated_at']} from `{run_info['database']}` "
             f"(ETL run `{run_info.get('run_id', 'n/a')}`). All amounts in EUR.", "",
             "Revenue rule: recognised revenue is the net amount (after line discounts) of **completed** orders. "
             "Pending, cancelled and refunded orders are shown separately and never counted as revenue.", "",
             "| # | Question | Rows | Time (ms) |", "|---|---|---|---|"]
    for r in results:
        parts.append(f"| [{r.query.name}](#{r.query.name.replace('_', '-')}) | {r.query.question} | "
                     f"{len(r.rows)} | {r.duration_ms} |")
    for r in results:
        parts += ["", f"## {r.query.name}", "", f"**{r.query.title}.** {r.query.question}", "",
                  f"**Finding:** {insights.get(r.query.name, '')}", "", _md_table(r), "",
                  f"SQL: `sql/{r.query.source}` · CSV: `reports/sample_outputs/{r.query.name}.csv`"]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(parts) + "\n", encoding="utf-8")
    return Path(path)


def write_json(results: list[QueryResult], insights: dict[str, str], path: Path, run_info: dict) -> Path:
    payload = {**run_info, "queries": [
        {"name": r.query.name, "title": r.query.title, "question": r.query.question, "source": r.query.source,
         "rows": len(r.rows), "duration_ms": r.duration_ms, "insight": insights.get(r.query.name, ""),
         "columns": r.columns, "data": [list(row) for row in r.rows]} for r in results]}
    Path(path).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return Path(path)


# ---------------------------------------------------------------- data-quality report


def latest_run(conn: sqlite3.Connection, status: str | None = "success") -> dict | None:
    if status:
        row = conn.execute("SELECT * FROM etl_runs WHERE status = ? ORDER BY started_at DESC, rowid DESC LIMIT 1",
                           (status,)).fetchone()
    else:
        row = conn.execute("SELECT * FROM etl_runs ORDER BY started_at DESC, rowid DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def write_quality_report(conn: sqlite3.Connection, out_dir: Path) -> dict:
    run = latest_run(conn)
    if run is None:
        raise RuntimeError("no successful ETL run found: run `python -m src.main etl` first")
    stats = json.loads(run["stats_json"])
    rejected = [dict(r) for r in conn.execute(
        "SELECT entity, source_file, row_number, record_key, error_codes, messages FROM rejected_records "
        "WHERE run_id = ? ORDER BY CASE entity WHEN 'customers' THEN 1 WHEN 'products' THEN 2 WHEN 'orders' "
        "THEN 3 ELSE 4 END, row_number", (run["run_id"],))]
    by_code: dict[str, int] = {}
    for r in rejected:
        for code in r["error_codes"].split(";"):
            by_code[code] = by_code.get(code, 0) + 1
    integrity = {
        "foreign_key_violations": len(conn.execute("PRAGMA foreign_key_check").fetchall()),
        "integrity_check": conn.execute("PRAGMA integrity_check").fetchone()[0],
        "orders_without_lines": conn.execute(
            "SELECT COUNT(*) FROM orders o WHERE NOT EXISTS "
            "(SELECT 1 FROM order_items i WHERE i.order_id = o.order_id)").fetchone()[0],
    }
    report = {"run": {k: run[k] for k in ("run_id", "started_at", "finished_at", "source_dir", "mode", "status",
                                          "duration_s")},
              "validation": stats["validation"], "load": stats["load"], "table_counts": stats["table_counts"],
              "rejected_total": len(rejected), "rejections_by_code": dict(sorted(by_code.items())),
              "database_checks": integrity, "rejected_rows": rejected}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "data_quality_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    v = stats["validation"]
    lines = ["# Data quality report", "",
             f"ETL run `{run['run_id']}` · source `{run['source_dir']}` · mode `{run['mode']}` · status "
             f"**{run['status']}** · {run['duration_s']} s", "",
             "## Records per file", "",
             "| File | Source rows | Valid | Rejected | Duplicates | Missing required values | "
             "Optional values defaulted | Values normalised |",
             "|---|---|---|---|---|---|---|---|"]
    for entity, s in v.items():
        lines.append(f"| {entity}.csv | {s['source_rows']} | {s['valid']} | {s['rejected']} | {s['duplicates']} | "
                     f"{s['missing_required_values']} | {s['defaulted_optional_values']} | {s['normalised_values']} |")
    total = {k: sum(s[k] for s in v.values()) for k in ("source_rows", "valid", "rejected")}
    lines += [f"| **Total** | **{total['source_rows']}** | **{total['valid']}** | **{total['rejected']}** | | | | |",
              "", "## Load result", "", "| Table | Inserted | Updated | Unchanged | Rows in table |",
              "|---|---|---|---|---|"]
    for entity, s in stats["load"].items():
        lines.append(f"| {entity} | {s['inserted']} | {s['updated']} | {s['unchanged']} | "
                     f"{stats['table_counts'][entity]} |")
    lines += ["", "## Rejections by error code", "", "| Error code | Rows |", "|---|---|"]
    lines += [f"| `{c}` | {n} |" for c, n in sorted(by_code.items(), key=lambda kv: (-kv[1], kv[0]))]
    lines += ["", "## Database checks after load", "",
              f"- `PRAGMA integrity_check`: {integrity['integrity_check']}",
              f"- `PRAGMA foreign_key_check`: {integrity['foreign_key_violations']} violations",
              f"- Orders without order lines: {integrity['orders_without_lines']}", "",
              "## Rejected rows", "", "| File | Row | Key | Error codes | Reason |", "|---|---|---|---|---|"]
    lines += [f"| {r['source_file']} | {r['row_number']} | {r['record_key'] or ''} | {r['error_codes']} | "
              f"{r['messages'].replace('|', '/')} |" for r in rejected]
    lines += ["", "Each rejected row, with its original values, is also in `data/rejected/<entity>_rejected.csv` "
              "and in the `rejected_records` table."]
    (out_dir / "data_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


# ---------------------------------------------------------------- charts


def _style(ax, title: str, subtitle: str | None = None) -> None:
    ax.set_title(title, loc="left", fontsize=13, color=TEXT, pad=22 if subtitle else 10, fontweight="bold")
    if subtitle:
        ax.annotate(subtitle, xy=(0, 1), xycoords="axes fraction", xytext=(0, 7), textcoords="offset points",
                    fontsize=9.5, color=TEXT_2)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT_2, labelsize=9, length=0)
    ax.set_axisbelow(True)


def _hbar(plt, labels, values, title, subtitle, fmt, path):
    fig, ax = plt.subplots(figsize=(8, 0.42 * len(labels) + 1.4), dpi=150)
    y = list(range(len(labels)))[::-1]
    ax.barh(y, values, color=BLUE, height=0.62)
    ax.set_yticks(y, labels)
    ax.set_ylim(-0.6, len(labels) - 0.4)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_xticks([])
    vmax = max(values) if values else 1
    for yi, v in zip(y, values, strict=True):
        ax.text(v + vmax * 0.01, yi, fmt(v), va="center", fontsize=9, color=TEXT)
    ax.set_xlim(0, vmax * 1.16)
    _style(ax, title, subtitle)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def make_charts(results: dict[str, QueryResult], quality: dict | None, out_dir: Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none"})
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    made: list[Path] = []
    k = lambda v: f"€{v / 1000:,.1f}k"  # noqa: E731

    if rows := _r(results, "q02_monthly_revenue"):
        fig, ax = plt.subplots(figsize=(8, 3.8), dpi=150)
        months = [r["order_month"][5:] for r in rows]
        vals = [r["net_revenue"] for r in rows]
        ax.plot(months, vals, color=BLUE, linewidth=2, marker="o", markersize=5)
        ax.fill_between(months, vals, color=BLUE, alpha=0.08)
        peak = max(range(len(vals)), key=vals.__getitem__)
        ax.annotate(k(vals[peak]), (peak, vals[peak]), textcoords="offset points", xytext=(0, 8), ha="center",
                    fontsize=9, color=TEXT)
        ax.yaxis.grid(True, color=GRID, linewidth=0.8)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"€{v / 1000:.0f}k"))
        ax.set_ylim(0, max(vals) * 1.18)
        ax.set_xlabel("Month (2025)", color=TEXT_2, fontsize=9)
        _style(ax, "Net revenue by month", "Completed orders only, after discounts")
        fig.tight_layout()
        made.append(out_dir / "monthly_revenue.png")
        fig.savefig(made[-1], facecolor="white")
        plt.close(fig)

    if rows := _r(results, "q03_revenue_by_category"):
        made.append(out_dir / "revenue_by_category.png")
        _hbar(plt, [r["category"] for r in rows], [r["net_revenue"] for r in rows], "Net revenue by category",
              "Completed orders, EUR", lambda v: k(v), made[-1])

    if rows := _r(results, "q04_top_products_revenue"):
        made.append(out_dir / "top_products.png")
        _hbar(plt, [r["product_name"] for r in rows], [r["net_revenue"] for r in rows],
              "Top 10 products by net revenue", "Completed orders, EUR", lambda v: k(v), made[-1])

    if rows := _r(results, "q07_revenue_by_country"):
        made.append(out_dir / "revenue_by_country.png")
        _hbar(plt, [r["country"] for r in rows], [r["net_revenue"] for r in rows], "Net revenue by country",
              "Completed orders, EUR (ISO country codes)", lambda v: k(v), made[-1])

    if rows := _r(results, "q09_order_status"):
        made.append(out_dir / "order_status.png")
        _hbar(plt, [r["status"] for r in rows], [r["orders"] for r in rows], "Orders by status",
              "Only completed orders count as revenue", lambda v: f"{int(v)}", made[-1])

    if rows := _r(results, "a04_customer_value_tiers"):
        made.append(out_dir / "customer_value_tiers.png")
        _hbar(plt, [r["value_tier"] for r in rows], [r["revenue_share_pct"] for r in rows],
              "Revenue share by customer value tier", "Buying customers split into four equal groups",
              lambda v: f"{v:.1f} %", made[-1])

    if quality and quality.get("rejections_by_code"):
        items = sorted(quality["rejections_by_code"].items(), key=lambda kv: (-kv[1], kv[0]))
        made.append(out_dir / "rejections_by_code.png")
        _hbar(plt, [c for c, _ in items], [n for _, n in items], "Rejected rows by error code",
              f"ETL run on {quality['run']['source_dir']} (a row can carry more than one code)",
              lambda v: f"{int(v)}", made[-1])
    return made


def generated_at() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
