"""
Download Florida Fantasy 5's winning numbers history (one PDF from the Florida
Lottery, regenerated daily, every drawing since 1995) and load it into lotto.db:
  data/raw/fl_ff.pdf   untouched download (gitignored, like data/raw)
  stg_fl_ff            staging: one row per line of the PDF, numbers as listed
Then the SQL files build:
  cln_ff               one row per drawing: midday or evening, drawn or sorted order
  ff_rules             rule periods (5 of 26, then 5 of 36)
  ff_draws             gold view, same columns as pb_draws / mm_draws

How the PDF reads: newest first; since the midday drawing began (2023-03-20)
each date has two lines, evening first, then midday (checked against
lottery.net for 2026-12-04). Through early 2005 the numbers are listed in the
order they were drawn; after that, low to high.
For a test without downloading: python src/fetch_fantasy5.py --file some.pdf
Robert Furuglyas 2026-12-16
In loving memory of Patricia Furuglyas
"""

# imports
import re
import ssl
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

from db import connect, run_sql_file
from ingest import DB_PATH, RAW_DIR, SQL_DIR, USER_AGENT

# constants
URL = "https://files.floridalottery.com/exptkt/ff.pdf"
OUT_FILE = RAW_DIR / "fl_ff.pdf"
LINE = re.compile(r"(\d\d/\d\d/\d\d)\s+(\d+)\s*-\s*(\d+)\s*-\s*(\d+)\s*-\s*(\d+)\s*-\s*(\d+)")   # 12/15/26  4 - 8 - 9 - 28 - 32
SQL_FILES = ["cln_ff.sql", "ff_rules.sql", "ff_draws.sql"]


# functions
def download(url: str, dest: Path) -> None:
    """Save the PDF at url to dest.
    Florida's file server only offers an older cipher that Python turns off by default
    (the handshake fails with UNEXPECTED_EOF). Allow it for this one download; the
    server's certificate is still checked."""
    ctx = ssl.create_default_context()
    ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60, context=ctx) as resp:
        dest.write_bytes(resp.read())


def parse(pdf: Path) -> pd.DataFrame:
    """Every drawing line in the PDF, in the PDF's own order (pages have two columns: read left, then right)."""
    rows = []
    for page_no, page in enumerate(PdfReader(pdf).pages, start=1):
        left, right = [], []
        for text in page.extract_text(extraction_mode="layout").splitlines():
            found = list(LINE.finditer(text))
            for i, m in enumerate(found):
                (left if i == 0 else right).append(m)
        for m in left + right:
            rows.append({
                "draw_date": datetime.strptime(m.group(1), "%m/%d/%y").strftime("%Y-%m-%d"),
                "n1": int(m.group(2)), "n2": int(m.group(3)), "n3": int(m.group(4)),
                "n4": int(m.group(5)), "n5": int(m.group(6)),
                "page": page_no,
            })
    df = pd.DataFrame(rows)
    df.insert(1, "line", df.groupby("draw_date").cumcount() + 1)   # 1 = first listed for that date (evening)
    df.insert(2, "lines", df.groupby("draw_date")["draw_date"].transform("size"))
    return df


# entry point
if __name__ == "__main__":
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 3 and sys.argv[1] == "--file":
        OUT_FILE.write_bytes(Path(sys.argv[2]).read_bytes())
    else:
        download(URL, OUT_FILE)
    staged = parse(OUT_FILE)
    if staged.empty or staged["lines"].max() > 2:
        raise SystemExit("The Fantasy 5 PDF didn't read as expected (no lines, or more than two drawings on a date).")

    conn = connect(DB_PATH)
    staged.to_sql("stg_fl_ff", conn, if_exists="replace", index=False)
    for name in SQL_FILES:
        run_sql_file(conn, SQL_DIR / name)
    print(f"{len(staged)} Fantasy 5 drawings, {staged['draw_date'].min()} to {staged['draw_date'].max()}")
    for drawing, order, n in conn.execute(
        "SELECT drawing, ball_order, COUNT(*) FROM cln_ff GROUP BY 1, 2 ORDER BY 1, 2"
    ):
        print(f"  {drawing:8s} {order:7s} {n}")
    conn.close()
