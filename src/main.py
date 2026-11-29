"""Command-line interface.

    python -m src.main init-db                      create the database schema (safe to re-run)
    python -m src.main etl [--source DIR] [--mode upsert|replace]
    python -m src.main validate [--source DIR]      check the source files without loading
    python -m src.main analyze                      run the 25 SQL queries, save CSV/Markdown/JSON
    python -m src.main report                       data-quality report + charts + analysis
    python -m src.main test                         run the pytest suite

Global options: --db PATH (overrides the configured database), --verbose.
Exit codes: 0 success, 1 run failed, 2 validation found rejected rows (validate only).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .config import ROOT, load_settings
from .logging_setup import setup_logging


def _settings(args):
    s = load_settings()
    if args.db:
        s = s.with_overrides(db_path=Path(args.db).resolve())
    return s


def cmd_init_db(args) -> int:
    from .load import connect, init_db, table_counts
    from .pipeline import public_path

    s = _settings(args)
    conn = connect(s.db_path)
    init_db(conn)
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') "
                                         "AND name NOT LIKE 'sqlite_%' ORDER BY type, name")]
    counts = table_counts(conn)
    conn.close()
    print(f"database ready: {public_path(s.db_path)}")
    print(f"objects: {', '.join(tables)}")
    print("rows: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


def cmd_etl(args) -> int:
    from .pipeline import run_etl

    s = _settings(args)
    setup_logging(s.log_dir, args.verbose)
    result = run_etl(s, Path(args.source).resolve() if args.source else None, args.mode)
    if not result.ok:
        print(f"ETL FAILED: {result.error}", file=sys.stderr)
        return 1
    v = result.stats["validation"]
    print(f"\nrun {result.run_id}: {sum(x['valid'] for x in v.values())} valid rows loaded, "
          f"{result.stats['rejected_total']} rejected, {result.stats['duration_s']} s")
    if result.stats["rejected_total"]:
        print("rejected rows written to data/rejected/ and the rejected_records table")
    return 0


def cmd_validate(args) -> int:
    from .extract import ExtractError
    from .pipeline import validate_only

    s = _settings(args)
    try:
        validation = validate_only(s, Path(args.source).resolve() if args.source else None)
    except ExtractError as exc:
        print(f"FILE ERROR {exc.code}: {exc.message}", file=sys.stderr)
        return 1
    for w in validation.warnings:
        print(f"warning: {w}")
    print(f"{'file':<16}{'rows':>7}{'valid':>8}{'rejected':>10}")
    for entity, st in validation.stats().items():
        print(f"{entity + '.csv':<16}{st['source_rows']:>7}{st['valid']:>8}{st['rejected']:>10}")
    rejected = validation.rejected()
    for r in rejected[: args.show]:
        print(f"  {r.entity}.csv row {r.row_number}: {', '.join(r.codes)} - {r.issues[0].message}")
    if len(rejected) > args.show:
        print(f"  ... {len(rejected) - args.show} more")
    return 2 if rejected else 0


def _analysis(args):
    from .analysis import run_all
    from .load import connect
    from .pipeline import public_path
    from .reporting import build_insights, generated_at, latest_run

    s = _settings(args)
    if not s.db_path.exists():
        raise SystemExit(f"no database at {public_path(s.db_path)}: run `python -m src.main etl` first")
    conn = connect(s.db_path)
    results = run_all(conn)
    insights = build_insights({r.query.name: r for r in results})
    for r in results:
        r.insight = insights.get(r.query.name, "")
    run = latest_run(conn) or {}
    info = {"generated_at": generated_at(), "database": public_path(s.db_path), "run_id": run.get("run_id")}
    return s, conn, results, insights, info


def cmd_analyze(args) -> int:
    from .reporting import write_json, write_markdown, write_result_csvs

    s, conn, results, insights, info = _analysis(args)
    conn.close()
    write_result_csvs(results, s.reports_dir / "sample_outputs")
    write_markdown(results, insights, s.reports_dir / "business_questions.md", info)
    write_json(results, insights, s.reports_dir / "analysis_results.json", info)
    for r in results:
        print(f"{r.query.name:<32}{len(r.rows):>4} rows {r.duration_ms:>7.2f} ms  {r.insight[:90]}")
    print(f"\n{len(results)} queries -> reports/business_questions.md, reports/analysis_results.json, "
          "reports/sample_outputs/")
    return 0


def cmd_report(args) -> int:
    from .reporting import make_charts, write_json, write_markdown, write_quality_report, write_result_csvs

    s, conn, results, insights, info = _analysis(args)
    quality = write_quality_report(conn, s.reports_dir)
    conn.close()
    write_result_csvs(results, s.reports_dir / "sample_outputs")
    write_markdown(results, insights, s.reports_dir / "business_questions.md", info)
    write_json(results, insights, s.reports_dir / "analysis_results.json", info)
    charts = make_charts({r.query.name: r for r in results}, quality, s.reports_dir / "charts")
    print(f"data quality: {quality['rejected_total']} rejected rows in run {quality['run']['run_id']} "
          f"-> reports/data_quality_report.md")
    print(f"analysis: {len(results)} queries -> reports/business_questions.md")
    print(f"charts: {', '.join(p.name for p in charts)} -> reports/charts/")
    return 0


def cmd_test(args) -> int:
    return subprocess.call([sys.executable, "-m", "pytest", "-q", *args.pytest_args], cwd=ROOT)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m src.main", description="CSV-to-SQL retail pipeline")
    parser.add_argument("--db", help="database file (default from config/settings.json)")
    parser.add_argument("--verbose", "-v", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="create the schema").set_defaults(func=cmd_init_db)
    p = sub.add_parser("etl", help="extract, validate, transform and load")
    p.add_argument("--source", help="folder with the four CSV files (default data/raw)")
    p.add_argument("--mode", choices=("upsert", "replace"), default="upsert")
    p.set_defaults(func=cmd_etl)
    p = sub.add_parser("validate", help="validate the source files without loading")
    p.add_argument("--source")
    p.add_argument("--show", type=int, default=15, help="rejected rows to list")
    p.set_defaults(func=cmd_validate)
    sub.add_parser("analyze", help="run the SQL analysis").set_defaults(func=cmd_analyze)
    sub.add_parser("report", help="write the data-quality report, analysis and charts").set_defaults(func=cmd_report)
    p = sub.add_parser("test", help="run the test suite")
    p.add_argument("pytest_args", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_test)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
