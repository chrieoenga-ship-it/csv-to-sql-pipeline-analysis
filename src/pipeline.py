"""The ETL run: extract -> validate/transform -> load, with run tracking.

Every run gets a row in etl_runs (status running -> success | failed) and its
rejected rows go to the rejected_records table and to data/rejected/*.csv.
"""

from __future__ import annotations

import csv
import json
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .config import FILE_SPECS, ROOT, SPEC_BY_ENTITY, Settings
from .extract import ExtractError, extract_all
from .load import LoadError, connect, init_db, load_records, table_counts
from .validate import DatasetValidation, validate_dataset

log = logging.getLogger("etl")


@dataclass
class RunResult:
    run_id: str
    status: str
    stats: dict
    validation: DatasetValidation | None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status == "success"


def public_path(path: Path) -> str:
    """Show paths relative to the project so reports never expose local folders."""
    path = Path(path).resolve()
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def validate_only(settings: Settings, source_dir: Path | None = None) -> DatasetValidation:
    """Extract and validate without touching the database (the `validate` command)."""
    extracts = extract_all(Path(source_dir or settings.source_dir), FILE_SPECS)
    return validate_dataset(extracts, settings)


def write_rejected_csv(validation: DatasetValidation, rejected_dir: Path) -> dict[str, str]:
    rejected_dir = Path(rejected_dir)
    rejected_dir.mkdir(parents=True, exist_ok=True)
    written = {}
    for spec in FILE_SPECS:
        rows = [r for r in validation.results[spec.entity] if not r.valid]
        target = rejected_dir / f"{spec.entity}_rejected.csv"
        with open(target, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["source_row", "record_key", "error_codes", "messages", *spec.columns])
            for r in rows:
                writer.writerow([r.row_number, r.key(spec.key) or "", ";".join(r.codes),
                                 " | ".join(i.message for i in r.issues),
                                 *[r.raw.get(c) if r.raw.get(c) is not None else "" for c in spec.columns]])
        written[spec.entity] = public_path(target)
    return written


def write_processed_csv(validation: DatasetValidation, processed_dir: Path) -> None:
    """The cleaned, normalised records exactly as they were loaded."""
    from .load import TABLES

    processed_dir = Path(processed_dir)
    processed_dir.mkdir(parents=True, exist_ok=True)
    for entity, (table, _, columns) in TABLES.items():
        with open(processed_dir / f"{table}_clean.csv", "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(columns)
            for record in validation.valid(entity):
                writer.writerow([record[c].isoformat() if hasattr(record[c], "isoformat") else
                                 ("" if record[c] is None else record[c]) for c in columns])


def run_etl(settings: Settings, source_dir: Path | None = None, mode: str = "upsert",
            write_files: bool = True) -> RunResult:
    source_dir = Path(source_dir or settings.source_dir)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    started = time.perf_counter()
    conn = connect(settings.db_path)
    init_db(conn)
    conn.execute("INSERT INTO etl_runs (run_id, started_at, source_dir, mode, status) VALUES (?, ?, ?, ?, ?)",
                 (run_id, _now(), public_path(source_dir), mode, "running"))
    conn.commit()
    log.info("run %s started: source=%s mode=%s", run_id, public_path(source_dir), mode)

    stats: dict = {"run_id": run_id, "mode": mode, "source_dir": public_path(source_dir)}
    validation = None
    try:
        extracts = extract_all(source_dir, FILE_SPECS)
        stats["files"] = {e: {"file": x.path.name, "sha256": x.sha256, "rows": len(x.rows),
                              "unexpected_columns": x.unexpected_columns} for e, x in extracts.items()}
        for e, x in extracts.items():
            log.info("extracted %-11s %5d rows from %s", e, len(x.rows), x.path.name)

        validation = validate_dataset(extracts, settings)
        for w in validation.warnings:
            log.warning(w)
        stats["validation"] = validation.stats()
        for e, s in stats["validation"].items():
            log.info("validated %-11s %5d valid, %4d rejected", e, s["valid"], s["rejected"])

        records = {spec.entity: validation.valid(spec.entity) for spec in FILE_SPECS}
        stats["load"] = load_records(conn, records, mode)
        for e, s in stats["load"].items():
            log.info("loaded    %-11s %5d inserted, %4d updated, %4d unchanged", e, s["inserted"], s["updated"],
                     s["unchanged"])
        stats["table_counts"] = table_counts(conn)

        rejected = validation.rejected()
        conn.executemany(
            "INSERT INTO rejected_records (run_id, entity, source_file, row_number, record_key, error_codes,"
            " messages, raw_record) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(run_id, r.entity, SPEC_BY_ENTITY[r.entity].filename, r.row_number,
              r.key(SPEC_BY_ENTITY[r.entity].key), ";".join(r.codes), " | ".join(i.message for i in r.issues),
              json.dumps(r.raw, ensure_ascii=False)) for r in rejected])
        stats["rejected_total"] = len(rejected)
        if write_files:
            stats["rejected_files"] = write_rejected_csv(validation, settings.rejected_dir)
            write_processed_csv(validation, settings.processed_dir)
        status, error = "success", None
    except ExtractError as exc:
        status, error = "failed", f"{exc.code}: {exc.message}"
    except LoadError as exc:
        status, error = "failed", str(exc)

    duration = round(time.perf_counter() - started, 3)
    stats["duration_s"] = duration
    conn.execute("UPDATE etl_runs SET finished_at = ?, status = ?, duration_s = ?, stats_json = ?, error = ? "
                 "WHERE run_id = ?", (_now(), status, duration, json.dumps(stats), error, run_id))
    conn.commit()
    conn.close()
    if error:
        log.error("run %s failed: %s", run_id, error)
    else:
        log.info("run %s finished in %.2fs: %d rejected rows", run_id, duration, stats["rejected_total"])
    return RunResult(run_id, status, stats, validation, error)
