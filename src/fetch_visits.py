"""
Download the site visit log (the "Visits" tab of the reports spreadsheet, filled
by the visits Google Form that every page sends one entry to) and load it into lotto.db:
  data/raw/visits/visits.csv   untouched download (gitignored, like data/raw)
  stg_site_visits              staging: the tab as-is, all text
  cln_site_visits              one row per page view: when, page, where from, new or returning
                               (came_from "inside" = a click within the site, "" = typed or bookmarked)
build_site.py adds these up into docs/data/visits.json.

Uses the same REPORTS_CSV_URL as fetch_reports.py, pointed at the Visits tab.
For a test without the sheet: python src/fetch_visits.py --file some.csv
Robert Furuglyas 2026-12-16
In loving memory of Patricia Furuglyas
"""

# imports
import os
import sys
from pathlib import Path

import pandas as pd

from db import connect
from fetch_reports import download, tab_url
from ingest import DB_PATH, RAW_DIR

# constants
OUT_FILE = RAW_DIR / "visits" / "visits.csv"
VISITS_GID = "1671413051"   # the "Visits" tab
COLUMNS = {   # form question -> column name in lotto.db
    "timestamp": "submitted",
    "page": "page",
    "came from": "came_from",
    "new or returning": "kind",
}
SITE_PREFIXES = r"^(www|m|l|lm|mobile)\."   # m.facebook.com, l.facebook.com ... -> facebook.com


# functions
def clean_visits(staged: pd.DataFrame) -> pd.DataFrame:
    """Staged rows -> clean page views. Test rows (page starting with TEST) are dropped."""
    out = pd.DataFrame({
        "submitted": pd.to_datetime(staged["submitted"], errors="coerce", format="mixed"),
        "page": staged["page"].str.strip(),
        "came_from": staged["came_from"].str.strip().str.lower().str.replace(SITE_PREFIXES, "", regex=True),
        "kind": staged["kind"].str.strip().str.lower(),
    })
    out = out[out["submitted"].notna() & (out["page"] != "") & ~out["page"].str.upper().str.startswith("TEST")]
    out["day"] = out["submitted"].dt.strftime("%Y-%m-%d")
    out["submitted"] = out["submitted"].dt.strftime("%Y-%m-%d %H:%M:%S")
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
        OUT_FILE.write_bytes(download(tab_url(url, VISITS_GID)))

    staged = pd.read_csv(OUT_FILE, dtype=str).fillna("")
    staged.columns = [COLUMNS.get(c.strip().lower(), c) for c in staged.columns]
    missing = set(COLUMNS.values()) - set(staged.columns)
    if missing:
        raise SystemExit(f"The visits tab is missing columns: {', '.join(sorted(missing))}")

    conn = connect(DB_PATH)
    staged.to_sql("stg_site_visits", conn, if_exists="replace", index=False)
    clean = clean_visits(staged)
    clean.to_sql("cln_site_visits", conn, if_exists="replace", index=False)
    conn.close()
    print(f"{len(staged)} rows downloaded, {len(clean)} page views kept")
