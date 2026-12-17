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
SITE_DIR = Path(__file__).resolve().parent.parent / "docs"
DATA_DIR = SITE_DIR / "data"
VISITS_SINCE = "2026-12-16"   # the day the visit counter went live
ASSET_LINK = re.compile(r'(assets/(?:site\.css|common\.js))(?:\?v=\d+)?"')   # style/script links in the pages
GAMES = {
    "powerball": {
        "label": "Powerball", "bonus": "Powerball",
        "draws": "pb_draws", "rules": "pb_rules", "bonus_max": "pb_max",
        "mo_table": "stg_mo_pb", "mo_date": "%d-%m-%Y",
        "clean": "cln_pb", "main_only": "AND drawing = 'main'",
    },
    "mega_millions": {
        "label": "Mega Millions", "bonus": "Mega Ball",
        "draws": "mm_draws", "rules": "mm_rules", "bonus_max": "mb_max",
        "mo_table": "stg_mo_mm", "mo_date": "%d-%b-%y",
        "clean": "cln_mm", "main_only": "",
    },
    "fantasy5": {   # Florida: no bonus ball, no jackpot history, midday and evening drawings since 2023-03-20
        "label": "Fantasy 5", "bonus": None,
        "draws": "ff_draws", "rules": "ff_rules", "bonus_max": "bonus_max",
        "mo_table": None, "mo_date": None,
        "clean": "cln_ff", "main_only": "",
        "drawings": ("midday", "evening"),   # which drawings to export (other games: just 'main')
    },
}
# Verification rules: the owner's video check plus REPORTS_NEEDED matching viewer reports.
REPORTS_NEEDED = 5     # viewer reports that must agree (the owner's check doesn't count toward these)
STRAY_ALLOWED = 1      # disagreeing viewer reports tolerated before a drawing is disputed


# functions
def load_draws(conn: sqlite3.Connection, table: str, drawings: tuple[str, ...]) -> list[list]:
    """
    One compact row per drawing, oldest first (midday before evening on the same day):
    [date, s1, s2, s3, s4, s5, bonus, d1, d2, d3, d4, d5, order_from, drawing]
    d1-d5 and order_from are null when the drop order isn't known; bonus is null in Fantasy 5.
    The main block then adds: tx order, mo order, owner's check, report count, status, video id,
    and drops the drawing name again for games that only have 'main' (keeps their files unchanged).
    """
    marks = ",".join("?" * len(drawings))
    rows = conn.execute(f"""
        SELECT draw_date, s1, s2, s3, s4, s5, pb, d1, d2, d3, d4, d5, order_from, drawing
        FROM {table}
        WHERE drawing IN ({marks})
        ORDER BY draw_date, CASE drawing WHEN 'midday' THEN 0 ELSE 1 END
    """, drawings).fetchall()
    return [[r[0]] + [int(v) if v is not None else None for v in r[1:12]] + [r[12], r[13]] for r in rows]


def load_source_orders(conn: sqlite3.Connection, table: str, main_only: str) -> dict[tuple, dict]:
    """Drop order as each source recorded it: {(date, drawing): {'tx': [..], 'mo': [..]}}."""
    has_drawing = any(c[1] == "drawing" for c in conn.execute(f"PRAGMA table_info({table})"))
    drawing = "drawing" if has_drawing else "'main'"
    rows = conn.execute(f"""
        SELECT draw_date, {drawing}, source, n1, n2, n3, n4, n5
        FROM {table}
        WHERE ball_order = 'drawn' {main_only}
    """).fetchall()
    orders: dict[tuple, dict] = {}
    for date, drawn_in, source, *balls in rows:
        orders.setdefault((date, drawn_in), {})[source] = [int(b) for b in balls]
    return orders


def load_owner_checks(conn: sqlite3.Connection, game: str) -> dict[tuple, list[int]]:
    """The owner's own video checks: {(date, drawing): [drop order]}."""
    rows = conn.execute("""
        SELECT draw_date, drawing, n1, n2, n3, n4, n5
        FROM verify_order
        WHERE game = ?
    """, (game,)).fetchall()
    return {(r[0], r[1]): [int(b) for b in r[2:]] for r in rows}


def load_videos(conn: sqlite3.Connection, game: str) -> dict[tuple, str]:
    """Official YouTube video ID for each drawing: {(date, drawing): video_id}. Empty if not fetched yet."""
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'draw_videos'").fetchone()
    if not exists:
        return {}
    rows = conn.execute(
        "SELECT draw_date, drawing, video_id FROM draw_videos WHERE game = ?", (game,)
    ).fetchall()
    return {(r[0], r[1]): r[2] for r in rows}


def load_viewer_reports(conn: sqlite3.Connection, game: str) -> dict[tuple, list[list[int]]]:
    """Viewer reports that count, for each drawing: {(date, drawing): [drop order, ...]}. Empty if none fetched yet."""
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'viewer_reports'").fetchone()
    if not exists:
        return {}
    rows = conn.execute(
        "SELECT draw_date, drawing, n1, n2, n3, n4, n5 FROM viewer_reports WHERE game = ? AND counted = 1", (game,)
    ).fetchall()
    reports: dict[tuple, list[list[int]]] = {}
    for date, drawing, *balls in rows:
        reports.setdefault((date, drawing), []).append([int(b) for b in balls])
    return reports


def verify_status(sources: dict, check: list[int] | None, reports: list[list[int]]) -> str:
    """
    'verified'  : owner's check + REPORTS_NEEDED viewer reports agree (and any source agrees)
    'disputed'  : something disagrees
    'progress'  : owner's check and/or viewer reports, not enough yet
    'source'    : a source recorded the drop order, nobody has checked the video
    'unknown'   : no drop order on record
    """
    if check is None and not reports:
        return "source" if sources else "unknown"
    target = check or max(reports, key=reports.count)       # the order to compare everything with
    agree = sum(r == target for r in reports)
    if any(order != target for order in sources.values()):
        return "disputed"
    if len(reports) - agree > STRAY_ALLOWED:
        return "disputed"
    if check is not None and agree >= REPORTS_NEEDED:
        return "verified"
    return "progress"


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


def load_visits(conn: sqlite3.Connection) -> dict | None:
    """Visits and page views per day, views per page, visits per referring site (None until fetch_visits.py has run).
    A visit is the first page someone opens (it didn't come from a click inside the site); later pages are views."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'cln_site_visits'").fetchone():
        return None
    days = conn.execute("""
        SELECT day,
               COUNT(*) AS views,
               SUM(came_from <> 'inside') AS visits,
               SUM(came_from <> 'inside' AND kind = 'new') AS new_visitors
        FROM cln_site_visits GROUP BY day ORDER BY day""").fetchall()
    pages = conn.execute("""
        SELECT page, COUNT(*) FROM cln_site_visits GROUP BY page ORDER BY 2 DESC, 1""").fetchall()
    sources = conn.execute("""
        SELECT CASE WHEN came_from = '' THEN 'direct' ELSE came_from END AS source, COUNT(*)
        FROM cln_site_visits WHERE came_from <> 'inside'      -- clicks within the site aren't a source
        GROUP BY source ORDER BY 2 DESC, 1 LIMIT 20""").fetchall()
    return {"since": VISITS_SINCE, "days": [list(r) for r in days],
            "pages": [list(r) for r in pages], "sources": [list(r) for r in sources]}


def stamp_versions(version: str) -> int:
    """
    Put ?v=<version> on every page's style and script links, so browsers
    fetch fresh copies after an update instead of using a saved old one.
    Returns how many pages were stamped.
    """
    count = 0
    for page in SITE_DIR.glob("*.html"):
        # newline="": keep each file's own line endings, so a Linux run (the nightly Action) and a
        # Windows run (the rig) don't flip every line of every page back and forth
        with open(page, encoding="utf-8", newline="") as f:
            text = f.read()
        new = ASSET_LINK.sub(rf'\1?v={version}"', text)
        if new != text:
            with open(page, "w", encoding="utf-8", newline="") as f:
                f.write(new)
            count += 1
    return count


# entry point
if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)   # read-only
    built = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    for key, game in GAMES.items():
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (game["draws"],)).fetchone():
            print(f"{key}: no {game['draws']} in lotto.db (its download failed?): keeping the old {key}.json")
            continue
        drawings = game.get("drawings", ("main",))
        draws = load_draws(conn, game["draws"], drawings)
        sources = load_source_orders(conn, game["clean"], game["main_only"])
        checks = load_owner_checks(conn, key)
        videos = load_videos(conn, key)
        viewer = load_viewer_reports(conn, key)
        for row in draws:
            drawing = row.pop()          # the drawing name goes last, after the added columns
            k = (row[0], drawing)
            src = sources.get(k, {})
            check = checks.get(k)
            reports = viewer.get(k, [])
            row += [src.get("tx"), src.get("mo"), check, len(reports),
                    verify_status(src, check, reports), videos.get(k)]
            if drawings != ("main",):
                row.append(drawing)      # [19]: 'midday' or 'evening'
        data = {
            "game": key,
            "label": game["label"],
            "bonus": game["bonus"],
            "built": built,
            "reports_needed": REPORTS_NEEDED,
            "rules": load_rules(conn, game["rules"], game["bonus_max"]),
            "draws": draws,
            "jackpots": load_jackpots(conn, game["mo_table"], game["mo_date"]) if game["mo_table"] else [],
        }
        path = DATA_DIR / f"{key}.json"
        path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        print(f"{path.name}: {len(data['draws'])} drawings, {len(data['jackpots'])} jackpots, "
              f"{path.stat().st_size / 1024:.0f} KB")
    visits = load_visits(conn)
    if visits is not None:   # no visit log yet (fetch_visits.py not run): leave visits.json as it is
        path = DATA_DIR / "visits.json"
        path.write_text(json.dumps(visits, separators=(",", ":")), encoding="utf-8")
        print(f"{path.name}: {sum(d[2] for d in visits['days'])} visits, "
              f"{sum(d[1] for d in visits['days'])} page views over {len(visits['days'])} days")
    version = datetime.now(UTC).strftime("%Y%m%d%H%M")
    print(f"{stamp_versions(version)} pages stamped with version {version}")
