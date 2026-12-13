"""
Imports data and prepares a dataset for ML operations.
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""

import pandas as pd

from db import connect
from ingest import DB_PATH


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


if __name__ == "__main__":
    for drawing in ("main", "double_play"):
        df = load_draws(drawing)
        print(drawing, len(df))
    print(df.tail())
    