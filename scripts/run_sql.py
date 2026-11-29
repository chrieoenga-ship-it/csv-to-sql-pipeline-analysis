"""Run SQL against the database and print the result as a table.

Uses Python's built-in sqlite3 module, so no separate sqlite3 command-line tool is needed.

    python scripts/run_sql.py "SELECT COUNT(*) FROM orders"
    python scripts/run_sql.py --file sql/business_questions.sql --name q03_revenue_by_category
    python scripts/run_sql.py --db database/retail.db "PRAGMA integrity_check"

The database is opened read-only.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.analysis import parse_queries  # noqa: E402


def render(columns: list[str], rows: list[tuple]) -> str:
    cells = [[("NULL" if v is None else f"{v:,.2f}" if isinstance(v, float) else str(v)) for v in r] for r in rows]
    widths = [max([len(c)] + [len(r[i]) for r in cells]) for i, c in enumerate(columns)]
    numeric = [all(isinstance(r[i], (int, float)) or r[i] is None for r in rows) for i in range(len(columns))]

    def line(values):
        return "  ".join(v.rjust(w) if n else v.ljust(w) for v, w, n in zip(values, widths, numeric, strict=True))

    out = [line(columns), "  ".join("-" * w for w in widths), *[line(r) for r in cells]]
    out.append(f"({len(rows)} row{'s' if len(rows) != 1 else ''})")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sql", nargs="?", help="SQL statement to run")
    parser.add_argument("--db", default=str(ROOT / "database" / "retail.db"))
    parser.add_argument("--file", help="query file with '-- name:' blocks")
    parser.add_argument("--name", help="block to run from --file")
    args = parser.parse_args(argv)

    if args.file:
        queries = {q.name: q for q in parse_queries(Path(args.file))}
        if args.name not in queries:
            parser.error(f"--name must be one of: {', '.join(queries)}")
        sql = queries[args.name].sql
    elif args.sql:
        sql = args.sql
    else:
        parser.error("give a SQL statement or --file and --name")

    db = Path(args.db)
    if not db.exists():
        parser.error(f"database not found: {db.name} (run `python -m src.main etl` first)")
    conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        cur = conn.execute(sql)
        rows = cur.fetchall()
        columns = [d[0] for d in cur.description] if cur.description else []
    except sqlite3.Error as exc:
        print(f"SQL error: {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    print(render(columns, rows) if columns else "(no result set)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
