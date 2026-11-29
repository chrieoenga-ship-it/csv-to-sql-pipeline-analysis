"""End-to-end: the ETL run, run tracking, repeatability, failures, reports and the CLI."""

import csv
import json
import sqlite3

from src.config import ROOT
from src.main import main
from src.pipeline import run_etl


def test_clean_run_loads_everything(settings, expected):
    result = run_etl(settings)
    assert result.ok and result.stats["rejected_total"] == 0
    assert result.stats["table_counts"] == expected["counts"]


def test_rerun_is_idempotent(settings):
    run_etl(settings)
    second = run_etl(settings)
    assert all(s["inserted"] == 0 and s["updated"] == 0 for s in second.stats["load"].values())


def test_runs_are_recorded(settings):
    first = run_etl(settings)
    conn = sqlite3.connect(settings.db_path)
    row = conn.execute("SELECT status, mode, source_dir, stats_json FROM etl_runs WHERE run_id = ?",
                       (first.run_id,)).fetchone()
    assert row[:3] == ("success", "upsert", "data/raw")
    assert json.loads(row[3])["validation"]["orders"]["valid"] == 1020


def test_quality_run_rejects_exactly_the_manifest(settings, manifest, expected):
    result = run_etl(settings, ROOT / "data" / "quality_test")
    assert result.ok
    assert result.stats["rejected_total"] == len(manifest) == expected["quality_test_injected_rows"]
    assert result.stats["table_counts"] == expected["counts"]
    conn = sqlite3.connect(settings.db_path)
    stored = conn.execute("SELECT COUNT(*) FROM rejected_records WHERE run_id = ?", (result.run_id,)).fetchone()[0]
    assert stored == len(manifest)
    with open(settings.rejected_dir / "order_items_rejected.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == sum(m["entity"] == "order_items" for m in manifest)
    assert all(r["error_codes"].startswith("E_") for r in rows)


def test_processed_files_hold_the_clean_records(settings):
    run_etl(settings)
    with open(settings.processed_dir / "orders_clean.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1020
    assert {r["status"] for r in rows} <= {"completed", "pending", "cancelled", "refunded"}


def test_missing_file_fails_the_run_and_loads_nothing(settings, source_copy):
    (source_copy / "orders.csv").unlink()
    result = run_etl(settings, source_copy)
    assert not result.ok and result.error.startswith("E_FILE_NOT_FOUND")
    conn = sqlite3.connect(settings.db_path)
    assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0
    assert conn.execute("SELECT status FROM etl_runs").fetchone()[0] == "failed"


def test_failed_run_keeps_previous_data(settings, source_copy):
    assert run_etl(settings).ok
    (source_copy / "products.csv").write_text("product_id,name\n", encoding="utf-8")
    assert not run_etl(settings, source_copy).ok
    conn = sqlite3.connect(settings.db_path)
    assert conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 36


def test_changed_source_updates_rows(settings, source_copy):
    run_etl(settings)
    text = (source_copy / "products.csv").read_text(encoding="utf-8").splitlines()
    pid = text[1].split(",")[0]
    text[1] = ",".join(text[1].split(",")[:3] + ["999.00"])
    (source_copy / "products.csv").write_text("\n".join(text) + "\n", encoding="utf-8")
    result = run_etl(settings, source_copy)
    assert result.stats["load"]["products"] == {"inserted": 0, "updated": 1, "unchanged": 35}
    conn = sqlite3.connect(settings.db_path)
    assert conn.execute("SELECT unit_price_cents FROM products WHERE product_id = ?", (pid,)).fetchone()[0] == 99900


def test_report_paths_are_project_relative(settings):
    result = run_etl(settings, ROOT / "data" / "quality_test")
    text = json.dumps(result.stats)
    assert str(ROOT) not in text


def _cli(settings, *args):
    return main(["--db", str(settings.db_path), *args])


def test_cli_end_to_end(settings, monkeypatch, capsys):
    monkeypatch.setenv("ETL_REPORTS_DIR", str(settings.reports_dir))
    monkeypatch.setenv("ETL_REJECTED_DIR", str(settings.rejected_dir))
    monkeypatch.setenv("ETL_LOG_DIR", str(settings.log_dir))
    monkeypatch.setenv("ETL_PROCESSED_DIR", str(settings.processed_dir))
    assert _cli(settings, "init-db") == 0
    assert _cli(settings, "validate") == 0
    assert _cli(settings, "validate", "--source", str(ROOT / "data" / "quality_test")) == 2
    assert _cli(settings, "etl", "--source", str(ROOT / "data" / "quality_test")) == 0
    assert _cli(settings, "analyze") == 0
    assert _cli(settings, "report") == 0
    reports = settings.reports_dir
    assert (reports / "data_quality_report.md").exists()
    assert len(list((reports / "sample_outputs").glob("*.csv"))) == 25
    assert len(list((reports / "charts").glob("*.png"))) == 7
    quality = json.loads((reports / "data_quality_report.json").read_text(encoding="utf-8"))
    assert quality["database_checks"] == {"foreign_key_violations": 0, "integrity_check": "ok",
                                          "orders_without_lines": 0}
    assert (settings.log_dir / "etl.log").read_text(encoding="utf-8").count("started") >= 1
    out = capsys.readouterr().out
    assert "49 rejected" in out


def test_cli_etl_failure_exit_code(settings, source_copy, monkeypatch):
    monkeypatch.setenv("ETL_LOG_DIR", str(settings.log_dir))
    monkeypatch.setenv("ETL_REJECTED_DIR", str(settings.rejected_dir))
    monkeypatch.setenv("ETL_PROCESSED_DIR", str(settings.processed_dir))
    (source_copy / "customers.csv").write_bytes("customer_id\nC\xe9".encode("latin-1"))
    assert _cli(settings, "etl", "--source", str(source_copy)) == 1
    assert _cli(settings, "validate", "--source", str(source_copy)) == 1


def test_sql_runner_prints_a_table(settings, capsys):
    import importlib.util

    run_etl(settings)
    spec = importlib.util.spec_from_file_location("run_sql", ROOT / "scripts" / "run_sql.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main(["--db", str(settings.db_path), "SELECT COUNT(*) AS orders FROM orders"]) == 0
    assert "1020" in capsys.readouterr().out
    assert module.main(["--db", str(settings.db_path), "--file", str(ROOT / "sql" / "business_questions.sql"),
                        "--name", "q09_order_status"]) == 0
    assert "completed" in capsys.readouterr().out
    assert module.main(["--db", str(settings.db_path), "DELETE FROM orders"]) == 1  # read-only connection
