"""
Download the viewer drop-order reports (the Google Form's responses sheet,
published as CSV) and load them into lotto.db:
  data/raw/reports/responses.csv  untouched download (gitignored, like data/raw)
  stg_viewer_reports              staging: the sheet as-is, all text
  cln_viewer_reports              one row per report, numbers split out, obvious problems noted
Then data/sql/viewer_reports.sql checks each report against its drawing and
marks which ones count (one per reporter per drawing).

The sheet's CSV link goes in the REPORTS_CSV_URL environment variable. The same
spreadsheet also holds the site visits tab (see fetch_visits.py), so each tab is
asked for by its number (gid): a published link with no gid hands out whichever
tab happens to be first.
For a test without the sheet: python src/fetch_reports.py --file some.csv
Robert Furuglyas 2026-12-15
In loving memory of Patricia Furuglyas
"""

# imports
import os
import re
import sys
import urllib.request
from pathlib import Path

import pandas as pd

from db import connect, run_sql_file
from ingest import DB_PATH, RAW_DIR, SQL_DIR

# constants
OUT_FILE = RAW_DIR / "reports" / "responses.csv"
RESPONSES_GID = "302664308"   # the "Responses" tab (a tab number, not a secret: useless without the link)
COLUMNS = {   # form question -> column name in lotto.db
    "timestamp": "submitted",
    "game": "game",
    "draw date": "draw_date",
    "drop order": "drop_order",
    "draw order": "drop_order",
    "reporter id": "reporter",
}
GAME_NAMES = {   # the form's game answer -> (game, drawing)
    "powerball": ("powerball", "main"), "mega_millions": ("mega_millions", "main"), "mega millions": ("mega_millions", "main"),
    "fantasy5 midday": ("fantasy5", "midday"), "fantasy5 evening": ("fantasy5", "evening"),
}
CLEAN_COLUMNS = ["submitted", "game", "drawing", "draw_date", "reporter", "n1", "n2", "n3", "n4", "n5", "problem"]


# functions
def download(url: str) -> bytes:
    """The responses sheet as CSV bytes."""
    with urllib.request.urlopen(url, timeout=30) as resp:
        return resp.read()


def tab_url(url: str, gid: str) -> str:
    """The published CSV link, pointed at one tab."""
    url = re.sub(r"&(gid|single)=[^&]*", "", url)
    return f"{url}&gid={gid}&single=true"


def clean_report(row: pd.Series) -> dict:
    """One staged report -> one clean row; 'problem' says why it can't count (None if it looks fine)."""
    out = dict.fromkeys(CLEAN_COLUMNS)
    when = pd.to_datetime(row["submitted"], errors="coerce", format="mixed")
    out["submitted"] = None if pd.isna(when) else when.strftime("%Y-%m-%d %H:%M:%S")
    out["game"], out["drawing"] = GAME_NAMES.get(" ".join(str(row["game"]).lower().split()), (None, None))
    date = pd.to_datetime(row["draw_date"], errors="coerce", format="mixed")
    out["draw_date"] = None if pd.isna(date) else date.strftime("%Y-%m-%d")
    out["reporter"] = str(row["reporter"]).strip() or None
    balls = [int(b) for b in re.findall(r"\d+", str(row["drop_order"]))]
    if len(balls) == 5 and len(set(balls)) == 5:
        out.update(zip(["n1", "n2", "n3", "n4", "n5"], balls, strict=True))

    if out["game"] is None:
        out["problem"] = "unknown game"
    elif out["draw_date"] is None:
        out["problem"] = "bad date"
    elif out["reporter"] in (None, "nan"):
        out["problem"] = "no reporter id"
    elif out["n1"] is None:
        out["problem"] = "not 5 different numbers"
    return out


# entry point
if __name__ == "__main__":
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 3 and sys.argv[1] == "--file":
        OUT_FILE.write_bytes(Path(sys.argv[2]).read_bytes())
    else:
        url = os.environ.get("REPORTS_CSV_URL")
        if not url:
            raise SystemExit("Set the REPORTS_CSV_URL environment variable first (see README).")
        OUT_FILE.write_bytes(download(tab_url(url, RESPONSES_GID)))

    staged = pd.read_csv(OUT_FILE, dtype=str).fillna("")
    staged.columns = [COLUMNS.get(c.strip().lower(), c) for c in staged.columns]
    missing = set(COLUMNS.values()) - set(staged.columns)
    if missing:
        raise SystemExit(f"The sheet is missing columns: {', '.join(sorted(missing))}")

    conn = connect(DB_PATH)
    staged.to_sql("stg_viewer_reports", conn, if_exists="replace", index=False)
    clean = pd.DataFrame([clean_report(r) for _, r in staged.iterrows()], columns=CLEAN_COLUMNS)
    clean = clean.astype({f"n{i}": "Int64" for i in range(1, 6)})
    clean.to_sql("cln_viewer_reports", conn, if_exists="replace", index=False)
    print(f"{len(staged)} reports downloaded")

    # viewer_reports.sql reads ff_draws: if tonight's Florida download failed, stand in an empty one
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'ff_draws'").fetchone():
        conn.execute("""CREATE VIEW ff_draws AS SELECT NULL AS draw_date, NULL AS drawing, NULL AS s1, NULL AS s2,
                        NULL AS s3, NULL AS s4, NULL AS s5 WHERE 0""")
    run_sql_file(conn, SQL_DIR / "viewer_reports.sql")
    for issue, n in conn.execute(
        "SELECT COALESCE(issue, 'counted'), COUNT(*) FROM viewer_reports GROUP BY 1 ORDER BY 2 DESC"
    ):
        print(f"  {issue}: {n}")
    conn.close()
