"""DuckDB helpers and the model build order."""

from pathlib import Path

import duckdb

# Dependency order. Explicit list beats parsing deps at this size.
MODELS = [
    "staging/stg_transfer_daily",
    "staging/stg_transfer_events",
    "staging/stg_quality_results",
    "staging/stg_change_log",
    "marts/fct_transfer_daily",
    "marts/fct_batch_daily",
    "marts/fct_quality_daily",
    "marts/mart_site_daily",
    "marts/mart_site_weekly",
    "marts/mart_site_summary",
    "marts/mart_fleet_scorecard",
]


def query(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    """Rows as dicts."""
    cursor = con.execute(sql)
    columns = [d[0] for d in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def build_model(con: duckdb.DuckDBPyConnection, sql_path: Path) -> str:
    """Materialise one .sql file as a table named after it."""
    name = sql_path.stem
    con.execute(f"create or replace table {name} as\n{sql_path.read_text()}")
    return name


def build_all(con: duckdb.DuckDBPyConnection, root: Path) -> list[tuple[str, int]]:
    """Build every model in order. Returns (name, row_count) pairs."""
    built = []
    for model in MODELS:
        name = build_model(con, root / "models" / f"{model}.sql")
        rows = con.execute(f"select count(*) from {name}").fetchone()[0]
        built.append((name, rows))
    return built
