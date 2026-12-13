"""
Imports data and prepares a dataset for ML operations.
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""
# imports
import pandas as pd

from db import connect
from ingest import DB_PATH

# constants
VAL_START = "2024-01-01"
TEST_START = "2025-01-01"

# functions
def load_draws(drawing: str) -> pd.DataFrame:
    """Load one drawing's rows from pb_draws, oldest first."""
    conn = connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT * FROM pb_draws WHERE drawing = ? ORDER BY draw_date",
        conn,
        params=(drawing,),
    )
    conn.close()
    return df

def split_by_date(df: pd.DataFrame, cutoff: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split df into rows before cutoff and rows on or after it."""
    before = df[df["draw_date"] < cutoff]
    after = df[df["draw_date"] >= cutoff]
    return before, after

# entry point
if __name__ == "__main__":
    df = load_draws("main")
    rest, test = split_by_date(df, TEST_START)
    train, val = split_by_date(rest, VAL_START)
    for name, part in (("train", train), ("val", val), ("test", test)):
        print(name, len(part), part["draw_date"].min(), part["draw_date"].max())
