"""EXTRACT: read the source CSV files.

File-level problems raise ExtractError (the run stops before anything is loaded):
missing file, unreadable encoding, missing required columns, duplicate columns.
An empty file (no bytes, or a header only) is allowed and gives zero records.
Row-level problems (too many or too few values) are kept on the record so the
validation stage rejects that row only. Column names are normalised here.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import FileSpec

MAX_FILE_BYTES = 50 * 1024 * 1024


class ExtractError(Exception):
    def __init__(self, code: str, message: str, filename: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.filename = filename


@dataclass
class SourceRow:
    row_number: int  # 1-based data row (header excluded)
    values: dict[str, str | None]
    error: tuple[str, str] | None = None  # (code, message) for a malformed row


@dataclass
class ExtractResult:
    spec: FileSpec
    path: Path
    sha256: str
    rows: list[SourceRow]
    unexpected_columns: list[str] = field(default_factory=list)
    renamed_columns: dict[str, str] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        return not self.rows


def normalise_column(name: str) -> str:
    """'  Customer ID ' -> 'customer_id'; 'Unit-Price' -> 'unit_price'."""
    name = name.strip().lower()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


def read_text(path: Path) -> tuple[str, str]:
    """Return (text, sha256). Accepts UTF-8 with or without a BOM; anything else is rejected."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise ExtractError("E_FILE_NOT_FOUND", f"Source file not found: {path.name}", path.name) from None
    except IsADirectoryError:
        raise ExtractError("E_FILE_NOT_FOUND", f"Expected a file but found a folder: {path.name}", path.name) from None
    if len(data) > MAX_FILE_BYTES:
        raise ExtractError("E_FILE_TOO_LARGE", f"{path.name} is larger than {MAX_FILE_BYTES} bytes", path.name)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ExtractError("E_ENCODING",
                           f"{path.name} is not valid UTF-8 (byte {exc.start}); re-save it as UTF-8",
                           path.name) from None
    return text, hashlib.sha256(data).hexdigest()


def extract_file(path: Path, spec: FileSpec) -> ExtractResult:
    path = Path(path)
    text, digest = read_text(path)
    if not text.strip():
        return ExtractResult(spec, path, digest, [])

    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        raw_header = next(reader)
    except csv.Error as exc:
        raise ExtractError("E_MALFORMED_CSV", f"{path.name}: header could not be parsed ({exc})", path.name) from None
    header = [normalise_column(h) for h in raw_header]
    renamed = {raw: norm for raw, norm in zip(raw_header, header, strict=True) if raw != norm}
    if len(set(header)) != len(header):
        raise ExtractError("E_DUPLICATE_COLUMNS", f"{path.name}: duplicate column names after normalisation", path.name)
    missing = [c for c in spec.required if c not in header]
    if missing:
        raise ExtractError("E_MISSING_COLUMNS", f"{path.name}: missing required columns: {', '.join(missing)}",
                           path.name)
    unexpected = [c for c in header if c not in spec.columns]

    rows: list[SourceRow] = []
    try:
        for i, values in enumerate(reader, start=1):
            if not values or all(not v.strip() for v in values):
                continue  # blank line
            record = {col: (values[idx] if idx < len(values) else None) for idx, col in enumerate(header)}
            row = SourceRow(i, {c: record.get(c) for c in spec.columns})
            if len(values) > len(header):
                row.error = ("E_MALFORMED_ROW", f"{len(values)} values for {len(header)} columns")
            elif len(values) < len(header):
                row.error = ("E_MALFORMED_ROW", f"only {len(values)} values for {len(header)} columns")
            rows.append(row)
    except csv.Error as exc:
        raise ExtractError("E_MALFORMED_CSV", f"{path.name}: could not be parsed ({exc})", path.name) from None
    return ExtractResult(spec, path, digest, rows, unexpected, renamed)


def extract_all(source_dir: Path, specs) -> dict[str, ExtractResult]:
    """Extract every file; fails fast on the first unusable file."""
    return {spec.entity: extract_file(Path(source_dir) / spec.filename, spec) for spec in specs}
