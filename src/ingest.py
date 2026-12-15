"""
Download and parse historic lottery draws (CSV).
Robert Furuglyas 2026-12-12
In loving memory of Patricia Furuglyas
"""

# Imports
import urllib.request
from pathlib import Path

from db import add_column_if_missing, connect, load_file, run_sql_file

# Data sources: (game, file name, url, header_row)
SOURCES = [
    # Powerball
    ("powerball", "mo_pb.xlsx", "https://www.molottery.com/powerball/past-winning-numbers.do?order=desc", 1),
    ("powerball", "ny_pb.csv", "https://data.ny.gov/api/v3/views/d6yy-54nr/export.csv?accessType=DOWNLOAD", 0),
    ("powerball", "tx_pb.csv", "https://www.texaslottery.com/export/sites/lottery/Games/Powerball/Winning_Numbers/powerball.csv", None),
    # Mega Millions
    ("mega_millions", "mo_mm.xlsx", "https://www.molottery.com/gameHistory.do?method=mmPrintout&order=desc", 1),
    ("mega_millions", "ny_mm.csv", "https://data.ny.gov/api/v3/views/5xaw-6ayf/export.csv?accessType=DOWNLOAD", 0),
    ("mega_millions", "tx_mm.csv", "https://www.texaslottery.com/export/sites/lottery/Games/Mega_Millions/Winning_Numbers/megamillions.csv", None),
]


# SQL files, run in this order after staging is loaded
SQL_FILES = [
    "cln_pb.sql",         # table designs
    "verify_order.sql",
    "verify_order_data.sql",  # hand-entered video checks
    "tx_transform.sql",   # refill cln_pb from staging
    "ny_transform.sql",
    "mo_transform.sql",
    "pb_rules.sql",
    "flag_errors.sql",    # views
    "pb_draws.sql",
    # Mega Millions: same steps
    "cln_mm.sql",
    "tx_mm_transform.sql",
    "ny_mm_transform.sql",
    "mo_mm_transform.sql",
    "mm_rules.sql",
    "mm_flag_errors.sql",
    "mm_draws.sql",
]


# Constants
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_DIR = DATA_DIR / "raw"
CLEANED_DIR = DATA_DIR / "cleaned"
SQL_DIR = DATA_DIR / "sql"
DB_PATH = SQL_DIR / "lotto.db"
CLEANED_COLUMNS = ["draw_date", "drawing", "ball_order", "n1", "n2", "n3", "n4", "n5", "pb", "multiplier"] # n1-n5 = main numbers, pb = Powerball
USER_AGENT = "lotto-research-script/1.0"


# Functions
def ensure_dir(path: Path) -> Path:
    """Create the folder if it doesn't exist and return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def download(url: str, dest: Path) -> Path:
    """Download the file at url and save it to dest. Return dest."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        dest.write_bytes(response.read())
    return dest


# Entry point
if __name__ == "__main__":
    # folders
    ensure_dir(SQL_DIR)

    # open the database
    conn = connect(DB_PATH)

    # download and load each source
    for game, file_name, url, header_row in SOURCES:
        folder = ensure_dir(RAW_DIR / game)
        file_path = download(url, folder / file_name)
        print(load_file(conn, file_path, header_row))

    # build the clean tables and views
    for name in SQL_FILES:
        run_sql_file(conn, SQL_DIR / name)
        print(name)
        if name == "verify_order.sql":   # databases made before the game column existed
            add_column_if_missing(conn, "verify_order", "game", "TEXT NOT NULL DEFAULT 'powerball'")

    # save and close
    conn.commit()
    conn.close()