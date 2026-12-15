"""
Handles SQLite database functions for lotto CSV files.
Robert Furuglyas 2026-12-12
In loving memory of Patricia Furuglyas
"""

import sqlite3
from pathlib import Path

import pandas as pd


def connect(db_path: Path) -> sqlite3.Connection:
    """Open (or create) the SQLite database at db_path and return the connection."""
    return sqlite3.connect(db_path)


def load_file(conn: sqlite3.Connection, file_path: Path, header_row: int | None) -> str:
    """
    Load a CSV/Excel file as-is into a staging table named stg_<file name>.
    Return the table name.
    """
    table = f"stg_{file_path.stem}"
    if file_path.suffix == ".xlsx":
        df = pd.read_excel(file_path, dtype=str, header=header_row)
    else:
        df = pd.read_csv(file_path, dtype=str, header=header_row)
    df.to_sql(table, conn, if_exists="replace", index=False)
    return table


def add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    """Add a column to an existing table, unless it's already there (SQLite has no ADD COLUMN IF NOT EXISTS)."""
    have = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
    if column not in have:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def run_sql_file(conn: sqlite3.Connection, sql_path: Path) -> None:
    """Run every statement in a .sql file."""
    conn.executescript(sql_path.read_text(encoding="utf-8"))