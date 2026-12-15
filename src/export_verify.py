"""
Save the hand-entered verify_order rows into a tracked SQL file,
so a fresh clone rebuilds them with the rest of the database.
Robert Furuglyas 2026-12-14
In loving memory of Patricia Furuglyas
"""

# Imports
from db import connect
from ingest import DB_PATH, SQL_DIR

# Constants
OUT_PATH = SQL_DIR / "verify_order_data.sql"
COLUMNS = ["game", "draw_date", "drawing", "method", "n1", "n2", "n3", "n4", "n5", "pb", "checked_on", "note"]


# Functions
def sql_value(value) -> str:
    """Write one value as SQL: NULL, a number, or a quoted string."""
    if value is None:
        return "NULL"
    if isinstance(value, int):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def export(rows: list[tuple]) -> str:
    """Turn verify_order rows into INSERT statements."""
    lines = [
        "-- Hand-entered video checks. Made by src/export_verify.py: edit the database, then re-export.",
        f"INSERT OR REPLACE INTO verify_order ({', '.join(COLUMNS)}) VALUES",
    ]
    values = [f"\t({', '.join(sql_value(v) for v in row)})" for row in rows]
    return "\n".join(lines) + "\n" + ",\n".join(values) + ";\n"


# Entry point
if __name__ == "__main__":
    conn = connect(DB_PATH)
    rows = conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM verify_order ORDER BY game, draw_date, drawing, method"
    ).fetchall()
    conn.close()

    # an empty table would wipe the saved checks, so stop instead
    if not rows:
        raise SystemExit("verify_order is empty: nothing exported, saved file left as it is.")

    OUT_PATH.write_text(export(rows), encoding="utf-8")
    print(f"{len(rows)} rows written to {OUT_PATH.name}")
