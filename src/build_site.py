"""
Export the drawings, rule periods and jackpot history to docs/data/*.json
for the website (GitHub Pages serves the docs/ folder).
Robert Furuglyas 2026-12-14
In loving memory of Patricia Furuglyas
"""

# imports
import json
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from ingest import DB_PATH

# constants
DATA_DIR = Path(__file__).resolve().parent.parent / "docs" / "data"
GAMES = {
    "powerball": {
        "label": "Powerball", "bonus": "Powerball",
        "draws": "pb_draws", "rules": "pb_rules", "bonus_max": "pb_max",
        "mo_table": "stg_mo_pb", "mo_date": "%d-%m-%Y",
    },
    "mega_millions": {
        "label": "Mega Millions", "bonus": "Mega Ball",
        "draws": "mm_draws", "rules": "mm_rules", "bonus_max": "mb_max",
        "mo_table": "stg_mo_mm", "mo_date": "%d-%b-%y",
    },
}


# functions
def load_draws(conn: sqlite3.Connection, table: str) -> list[list]:
    """
    One compact row per main drawing:
    [date, s1, s2, s3, s4, s5, bonus, d1, d2, d3, d4, d5, order_from]
    d1-d5 and order_from are null when the drop order isn't known.
    """
    rows = conn.execute(f"""
        SELECT draw_date, s1, s2, s3, s4, s5, pb, d1, d2, d3, d4, d5, order_from
        FROM {table}
        WHERE drawing = 'main'
        ORDER BY draw_date
    """).fetchall()
    return [[r[0]] + [int(v) if v is not None else None for v in r[1:12]] + [r[12]] for r in rows]


def load_rules(conn: sqlite3.Connection, table: str, bonus_max: str) -> list[dict]:
    """Rule periods: start, end (null = still running), white_max, bonus_max."""
    rows = conn.execute(f"""
        SELECT start_date, end_date, white_max, {bonus_max}
        FROM {table}
        ORDER BY start_date
    """).fetchall()
    return [{"start": r[0], "end": r[1], "white_max": r[2], "bonus_max": r[3]} for r in rows]


def money(text: str | None) -> float | None:
    """'$20 million' -> 20.0, '$1.2 billion' -> 1200.0 (millions of dollars)."""
    match = re.search(r"\$([\d,.]+)\s*(million|billion)", text or "", re.IGNORECASE)
    if match is None:
        return None
    value = float(match.group(1).replace(",", ""))
    return value * 1000 if match.group(2).lower() == "billion" else value


def winners(text: str | None) -> int:
    """Missouri winner counts look like '9+3' (base + multiplier); add them up."""
    return sum(int(n) for n in re.findall(r"\d+", text or ""))


def load_jackpots(conn: sqlite3.Connection, table: str, date_format: str) -> list[list]:
    """
    Missouri's file has the advertised jackpot and Missouri winner counts.
    Row: [date, jackpot in $ millions, won (1 if the next jackpot drops), Missouri winners]
    """
    cur = conn.execute(f'SELECT * FROM "{table}"')
    names = [d[0] for d in cur.description]
    prize_cols = [n for n in names
                  if ("of5" in n or n == "MB+MP") and not n.endswith(".1")]  # .1 = Double Play
    rows = []
    for record in cur:
        row = dict(zip(names, record))
        date = datetime.strptime(row["Draw Date"], date_format).strftime("%Y-%m-%d")
        rows.append([date, money(row["Jackpot"]), sum(winners(row[c]) for c in prize_cols)])
    rows.sort()
    out = []
    for i, (date, jackpot, mo_winners) in enumerate(rows):
        nxt = rows[i + 1][1] if i + 1 < len(rows) else None
        won = int(jackpot is not None and nxt is not None and nxt < jackpot)
        out.append([date, jackpot, won, mo_winners])
    return out


# entry point
if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)   # read-only
    built = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    for key, game in GAMES.items():
        data = {
            "game": key,
            "label": game["label"],
            "bonus": game["bonus"],
            "built": built,
            "rules": load_rules(conn, game["rules"], game["bonus_max"]),
            "draws": load_draws(conn, game["draws"]),
            "jackpots": load_jackpots(conn, game["mo_table"], game["mo_date"]),
        }
        path = DATA_DIR / f"{key}.json"
        path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        print(f"{path.name}: {len(data['draws'])} drawings, {len(data['jackpots'])} jackpots, "
              f"{path.stat().st_size / 1024:.0f} KB")
