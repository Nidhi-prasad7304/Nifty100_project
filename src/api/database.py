"""
FastAPI database utilities.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "data" / "db" / "nifty100.db"


def get_db_connection() -> sqlite3.Connection:
    """Create and return a SQLite database connection."""

    connection = sqlite3.connect(DB_PATH)

    connection.row_factory = sqlite3.Row

    return connection


def get_db() -> Generator[sqlite3.Connection, None, None]:
    """Yield a database connection and close it afterward."""

    connection = get_db_connection()

    try:
        yield connection
    finally:
        connection.close()
