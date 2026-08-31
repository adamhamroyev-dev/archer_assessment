"""Runs every .sql assertion in this folder. Each returns offending rows, so empty = pass."""

from pathlib import Path

import pytest

from db import query

SQL_TESTS = sorted(Path(__file__).parent.glob("*.sql"))


@pytest.mark.parametrize("sql_file", SQL_TESTS, ids=lambda p: p.stem)
def test_assertion(con, sql_file):
    rows = query(con, sql_file.read_text())
    assert not rows, f"{len(rows)} offending row(s), first: {rows[0]}"
