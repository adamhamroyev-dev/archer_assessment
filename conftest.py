"""Builds the model once per pytest session."""

import os
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parent


@pytest.fixture(scope="session")
def con():
    os.chdir(ROOT)  # model SQL reads data/ relatively
    from db import build_all

    connection = duckdb.connect()
    build_all(connection, ROOT)
    return connection
