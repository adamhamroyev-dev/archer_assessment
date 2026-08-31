"""Build the model, run the assertions, write the outputs.

    python run.py

Exits non-zero if an assertion fails
"""

import os
import sys
from pathlib import Path

import duckdb

from db import build_all, query
from report import render_report

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"

EXPORTS = [
    "mart_site_daily",
    "mart_site_weekly",
    "mart_site_summary",
    "mart_fleet_scorecard",
]


def build(con):
    print("Building models")
    for name, rows in build_all(con, ROOT):
        print(f"  {name:<22} {rows:>5} rows")


def run_assertions(con):
    """Each test returns offending rows, so zero rows means pass."""
    print("\nRunning assertions")
    failed = 0
    for path in sorted((ROOT / "tests").glob("*.sql")):
        rows = query(con, path.read_text())
        print(f"  {'FAIL' if rows else 'PASS'}  {path.stem}")
        for row in rows[:5]:
            print(f"          {row}")
        failed += bool(rows)
    return failed


def export(con):
    print("\nExporting outputs")
    OUTPUTS.mkdir(exist_ok=True)
    for name in EXPORTS:
        target = OUTPUTS / f"{name}.csv"
        con.execute(f"copy {name} to '{target.as_posix()}' (header, delimiter ',')")
        print(f"  outputs/{target.name}")


def main():
    os.chdir(ROOT)  # model SQL reads data/ relatively
    con = duckdb.connect()

    build(con)
    failed = run_assertions(con)
    export(con)

    render_report(con, OUTPUTS)
    print("  outputs/FINDINGS.md + charts")

    if failed:
        print(f"\n{failed} assertion(s) FAILED")
        return 1
    print("\nAll assertions passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
