"""Run the SQL analysis files and return the results.

A query file is split into blocks. A block starts at a "-- name:" line and may carry
"-- title:" and "-- question:" lines; the SQL follows. Queries take no user input,
so nothing is interpolated into SQL text.
"""

from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import ROOT

SQL_DIR = ROOT / "sql"
QUERY_FILES = (SQL_DIR / "business_questions.sql", SQL_DIR / "advanced_analysis.sql")


@dataclass
class Query:
    name: str
    title: str
    question: str
    sql: str
    source: str


@dataclass
class QueryResult:
    query: Query
    columns: list[str]
    rows: list[tuple]
    duration_ms: float = 0.0
    insight: str = field(default="")

    def as_dicts(self) -> list[dict]:
        return [dict(zip(self.columns, row, strict=True)) for row in self.rows]


def parse_queries(path: Path) -> list[Query]:
    text = Path(path).read_text(encoding="utf-8")
    queries = []
    for block in re.split(r"(?m)^(?=-- name:)", text):
        if not block.startswith("-- name:"):
            continue
        meta, body = {}, []
        for line in block.splitlines():
            m = re.match(r"--\s*(name|title|question):\s*(.+)$", line)
            if m and not body:
                meta[m.group(1)] = m.group(2).strip()
            elif not line.lstrip().startswith("--") or body:
                body.append(line)
        sql = "\n".join(body).strip()
        if not sql:
            raise ValueError(f"{Path(path).name}: query {meta.get('name')} has no SQL")
        queries.append(Query(meta["name"], meta.get("title", meta["name"]), meta.get("question", ""), sql,
                             Path(path).name))
    names = [q.name for q in queries]
    if len(names) != len(set(names)):
        raise ValueError(f"{Path(path).name}: duplicate query names")
    return queries


def load_queries(files=QUERY_FILES) -> list[Query]:
    return [q for f in files for q in parse_queries(f)]


def run_query(conn: sqlite3.Connection, query: Query) -> QueryResult:
    start = time.perf_counter()
    cur = conn.execute(query.sql)
    rows = [tuple(r) for r in cur.fetchall()]
    columns = [d[0] for d in cur.description]
    return QueryResult(query, columns, rows, round((time.perf_counter() - start) * 1000, 2))


def run_all(conn: sqlite3.Connection, queries: list[Query] | None = None) -> list[QueryResult]:
    return [run_query(conn, q) for q in (queries or load_queries())]
