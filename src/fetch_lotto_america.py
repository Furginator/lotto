"""
Lotto America drawings into lotto.db. One game, one history: MUSL holds a single drawing for
every state that sells it, so the state sites only repeat it. Four copies are read, and each
is kept apart until the SQL compares them:
  MUSL Game Service API (api.musl.com), the main source: every drawing since 2017-11-15 with the
      balls in the order they were drawn (checked against video for Powerball), the Star Ball,
      All Star Bonus, jackpot and cash value. One request per drawing, at most 200 an hour, so
      the first full read takes about six hours; drawings read are added to the end of the tracked
      file data/lotto_america/musl.csv, and the full replies (with winners by prize tier) in
      data/raw/musl/. Needs the MUSL_API_KEY environment variable; without it this source is skipped.
  powerball.com (MUSL, the official game site): every drawing since 2017-11-15.
      The results list gives the dates; each drawing's own page gives the balls, Star Ball,
      All Star Bonus and jackpot. Pages already read are added to the end of a
      tracked file, data/lotto_america/powerball_com.csv, so a night's run only reads the new drawings.
  North Dakota Lottery: this year and last year (two pages).
  West Virginia Lottery: the last 12 months, one CSV download (the file list gives its current key).
Staging tables, then the SQL files build:
  cln_la          one row per drawing per source, as listed (every source sorts the balls)
  la_rules        rule periods: 5 of 52 + Star Ball 1-10 throughout; ball machines until
                  2023-04-17, a digital draw system from then on
  la_draws        gold view, same columns as pb_draws / mm_draws (pb = the Star Ball, d1-d5 from MUSL)
  la_flag_errors  drawings where the sources disagree, a ball is out of range, or a state lists
                  a drawing powerball.com doesn't have
Every source but MUSL lists the balls low to high.

Run:  python src/fetch_lotto_america.py            (--no-states: skip the state cross-checks)
Robert Furuglyas 2026-12-24
In loving memory of Patricia Furuglyas
"""

# imports
import csv
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from db import connect, run_sql_file
from ingest import DATA_DIR, DB_PATH, SQL_DIR, USER_AGENT

# constants
FIRST_YEAR = 2017                       # first drawing 2017-11-15 (the 2017 results list starts there)
PAUSE = 1.5                             # seconds between requests to any one site
LIST_URL = "https://www.powerball.com/previous-results?gc=lotto-america&sd={y}-01-01&ed={y}-12-31&pg={pg}"
DRAW_URL = "https://www.powerball.com/draw-result?gc=lotto-america&date={d}"
ND_URLS = ["https://lottery.nd.gov/public/games/LottoAmericaWinningNumbersCurrentYear",
           "https://lottery.nd.gov/public/games/LottoAmericaWinningNumbersPreviousYear"]
WV_LIST = "https://gateway.loyalty.wvlottery.com/services/jackpot/api/v1/winning-number-results/file-path/16"
WV_FILE = "https://gateway.loyalty.wvlottery.com/services/media/api/file/{key}"
ARCHIVE = DATA_DIR / "lotto_america" / "powerball_com.csv"
MUSL_URL = "https://api.musl.com/v3/drawreport?GameCode=lotto-america&DrawDate={d}"
MUSL_ARCHIVE = DATA_DIR / "lotto_america" / "musl.csv"
MUSL_RAW = DATA_DIR / "raw" / "musl"
MUSL_FIELDS = ["draw_date", "d1", "d2", "d3", "d4", "d5", "star_ball", "all_star_bonus", "jackpot", "cash_value", "next_date"]
FIRST_DRAW = "2017-11-15"
FIELDS = ["draw_date", "n1", "n2", "n3", "n4", "n5", "star_ball", "all_star_bonus", "jackpot", "cash_value"]
SQL_FILES = ["cln_la.sql", "la_rules.sql", "la_draws.sql", "la_flag_errors.sql"]
TAGS = re.compile(r"<[^>]+>")


# functions
def get(url: str, ajax: bool = False) -> str:
    headers = {"User-Agent": USER_AGENT}
    if ajax:
        headers["X-Requested-With"] = "XMLHttpRequest"      # the results list's "Load More" asks this way
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as resp:
        text = resp.read().decode("utf-8", errors="replace")
    time.sleep(PAUSE)
    return text


def text_of(fragment: str) -> str:
    return " ".join(html.unescape(TAGS.sub(" ", fragment)).split())


def musl_key() -> str | None:
    """MUSL_API_KEY from the environment (GitHub secret on the nightly run), or, on Windows, the
    user's saved environment variables (so a session started before the key was set still finds it)."""
    key = os.environ.get("MUSL_API_KEY")
    if not key and sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                key = winreg.QueryValueEx(k, "MUSL_API_KEY")[0]
        except OSError:
            key = None
    return key.strip() if key else None


def musl_report(key: str, d: str) -> dict:
    """One drawing's report, keeping inside MUSL's allowance (200 requests an hour)."""
    req = urllib.request.Request(MUSL_URL.format(d=d), headers={"x-api-key": key, "Accept": "application/json",
                                                                "User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                left, reset = resp.headers.get("x-rate-limit-remaining"), resp.headers.get("x-rate-limit-reset")
                report = json.loads(resp.read())
            time.sleep(PAUSE)
            if left is not None and int(left) <= 2 and reset:
                wait_until(reset)
            return report
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 2:
                raise RuntimeError(f"MUSL {d}: HTTP {e.code}") from None   # never echo the request (it holds the key)
            wait_until(e.headers.get("x-rate-limit-reset"))
    raise RuntimeError(f"MUSL {d}: no reply")


def wait_until(reset: str | None) -> None:
    """Sleep until the allowance resets (a timestamp like 2026-12-24T15:30:02.92Z), or an hour if unknown."""
    try:
        when = datetime.fromisoformat(reset[:26].rstrip("Z") + "+00:00")
        seconds = (when - datetime.now(timezone.utc)).total_seconds() + 10
    except (TypeError, ValueError):
        seconds = 3600
    print(f"  MUSL allowance used up; waiting {seconds / 60:.0f} min", flush=True)
    time.sleep(max(seconds, 10))


def musl_row(report: dict) -> dict:
    whites = sorted((n for n in report["numbers"] if n["ruleCode"] == "red-balls"), key=lambda n: n["orderDrawn"])
    one = lambda rule: next((int(n["value"]) for n in report["numbers"] if n["ruleCode"] == rule), "")
    gp = report.get("grandPrize") or {}
    if len(whites) != 5 or [n["orderDrawn"] for n in whites] != [1, 2, 3, 4, 5]:
        raise ValueError(f"{report.get('drawDate')}: MUSL report didn't have five balls in drawn order")
    return dict(draw_date=report["drawDate"], **{f"d{i + 1}": int(n["value"]) for i, n in enumerate(whites)},
                star_ball=one("star-ball"), all_star_bonus=one("all-star-bonus"),
                jackpot=gp.get("advertized", ""), cash_value=gp.get("cash", ""),
                next_date=(report.get("nextDrawing") or {}).get("drawDate", ""))


def update_musl(key: str) -> pd.DataFrame:
    """Walk the drawings from the last one on file (or the first ever) through each report's next drawing."""
    have = {}
    if MUSL_ARCHIVE.exists():
        with open(MUSL_ARCHIVE, newline="", encoding="utf-8") as f:
            have = {r["draw_date"]: r for r in csv.DictReader(f)}
    MUSL_RAW.mkdir(parents=True, exist_ok=True)
    d = (have[max(have)]["next_date"] or max(have)) if have else FIRST_DRAW   # pick up after the newest on file
    start = len(have)
    while d and d <= date.today().isoformat():
        report = musl_report(key, d)
        if report.get("statusCode") != "complete":
            break                                # tonight's drawing isn't in yet
        (MUSL_RAW / f"lotto-america_{d}.json").write_text(json.dumps(report), encoding="utf-8")
        row = musl_row(report)
        have[row["draw_date"]] = row
        append_row(MUSL_ARCHIVE, MUSL_FIELDS, row)
        if (len(have) - start) % 50 == 0:
            print(f"  MUSL: {len(have)} drawings on file (through {d})", flush=True)
        if not row["next_date"] or row["next_date"] == d:
            break
        d = row["next_date"]
    print(f"MUSL: {len(have)} drawings on file, {len(have) - start} new", flush=True)
    return pd.DataFrame(sorted(have.values(), key=lambda r: r["draw_date"]), columns=MUSL_FIELDS)


def list_dates() -> list[str]:
    """Every drawing date on powerball.com's results list, year by year."""
    dates = set()
    for y in range(FIRST_YEAR, date.today().year + 1):
        pg = 1
        while True:
            found = re.findall(r'draw-result\?gc=lotto-america[^"]*?[?&;]date=(\d{4}-\d\d-\d\d)', get(LIST_URL.format(y=y, pg=pg), ajax=True))
            if not found:
                break
            dates.update(found)
            pg += 1
    if not any(d.startswith(str(FIRST_YEAR)) for d in dates):
        raise SystemExit(f"powerball.com's results list didn't read as expected (no {FIRST_YEAR} drawings found).")
    return sorted(dates)


def read_draw(d: str) -> dict:
    """One drawing's page: five balls, Star Ball, All Star Bonus, jackpot and cash value."""
    page = get(DRAW_URL.format(d=d))
    whites = [int(text_of(x)) for x in re.findall(r'class="form-control col red-balls item-lotto-america">(.*?)</div>\s*</div>', page, re.S)]
    star = [int(text_of(x)) for x in re.findall(r'class="form-control col star-ball item-lotto-america">(.*?)</div>\s*</div>', page, re.S)]
    bonus = re.search(r'All Star Bonus\s*<span class="multiplier">\s*(\d+)x', page)
    jackpot = re.search(r'Estimated Jackpot:\s*</span>\s*<span>([^<]*)</span>', page)
    cash = re.search(r'Cash Value:\s*</span>\s*<span>([^<]*)</span>', page)
    canonical = re.search(r'rel="canonical" href="[^"]*date=(\d{4}-\d\d-\d\d)"', page)
    if len(whites) != 5 or len(star) != 1 or not canonical or canonical.group(1) != d:
        raise ValueError(f"{d}: page didn't read as one Lotto America drawing ({len(whites)} balls, {len(star)} Star Balls)")
    return dict(draw_date=d, **{f"n{i + 1}": b for i, b in enumerate(whites)}, star_ball=star[0],
                all_star_bonus=int(bonus.group(1)) if bonus else "",
                jackpot=jackpot.group(1).strip() if jackpot else "", cash_value=cash.group(1).strip() if cash else "")


def update_archive() -> pd.DataFrame:
    """Read the drawings powerball.com lists that the tracked archive doesn't have yet."""
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    have = {}
    if ARCHIVE.exists():
        with open(ARCHIVE, newline="", encoding="utf-8") as f:
            have = {r["draw_date"]: r for r in csv.DictReader(f)}
    new = [d for d in list_dates() if d not in have]
    print(f"powerball.com: {len(have)} drawings on file, {len(new)} new", flush=True)
    for i, d in enumerate(new, 1):
        have[d] = read_draw(d)
        append_row(ARCHIVE, FIELDS, have[d])                # a stopped run keeps what it read
        if i % 50 == 0 or i == len(new):
            print(f"  read {i} of {len(new)} (through {d})", flush=True)
    return pd.DataFrame(sorted(have.values(), key=lambda r: r["draw_date"]), columns=FIELDS)


def append_row(path: Path, fields: list[str], row: dict) -> None:
    """The archives only grow: a new drawing goes on the end, nothing already there is rewritten."""
    new_file = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n")
        if new_file:
            w.writeheader()
        w.writerow(row)


def dollars(text: str) -> float | None:
    """'$6.08 Million', '$6.08 million', '$6,080,000' -> 6080000.0"""
    m = re.search(r"\$\s*([\d,.]+)\s*(million|billion)?", text or "", re.I)
    if not m:
        return None
    scale = {"million": 1e6, "billion": 1e9}.get((m.group(2) or "").lower(), 1)
    return round(float(m.group(1).replace(",", "")) * scale)


def state_row(day: str, balls: list[str], star: str, bonus: str, jackpot: str) -> dict:
    m, d, y = day.split("/")
    return dict(draw_date=f"{y}-{int(m):02d}-{int(d):02d}", **{f"n{i + 1}": int(b) for i, b in enumerate(balls)},
                star_ball=int(star), all_star_bonus=int(bonus) if bonus else None, jackpot=jackpot, jackpot_usd=dollars(jackpot))


def read_nd() -> pd.DataFrame:
    rows = []
    for url in ND_URLS:
        for tr in re.findall(r"<tr>(.*?)</tr>", get(url), re.S):
            cells = [text_of(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(cells) == 5 and re.fullmatch(r"\d\d?/\d\d?/\d{4}", cells[0]):
                rows.append(state_row(cells[0], re.findall(r"\d+", cells[1]), cells[2], cells[3], cells[4]))
    return pd.DataFrame(rows)


def read_wv() -> pd.DataFrame:
    """West Virginia Lottery's 12-month download: one CSV, newest drawing first."""
    files = json.loads(get(WV_LIST))                    # the four files (1, 3, 6, 12 months); keys change when rebuilt
    text = get(WV_FILE.format(key=files["filePaths"]["12"]["fileKey"]))
    rows = []
    for r in csv.DictReader(text.splitlines()):
        rows.append(dict(
            draw_date=r["Date"][:10],                   # "2026-12-23 21:59:00" -> "2026-12-23"
            **{f"n{i}": int(r[f"Number {i}"]) for i in range(1, 6)},
            star_ball=int(r["Star Ball"]),
            all_star_bonus=int(r["All Star Bonus"]) if r["All Star Bonus"] else None,
            jackpot=r["Jackpot"],
            jackpot_usd=dollars(r["Jackpot"]),
        ))
    return pd.DataFrame(rows).drop_duplicates("draw_date")


# entry point
if __name__ == "__main__":
    key = musl_key()
    musl = update_musl(key) if key else None
    if musl is None:
        print("MUSL: no MUSL_API_KEY, skipped (drawn order and the main source need it)")
    pbcom = update_archive()
    conn = connect(DB_PATH)
    if musl is not None:
        drawn = musl[["d1", "d2", "d3", "d4", "d5"]].astype(int).to_numpy()
        musl[["n1", "n2", "n3", "n4", "n5"]] = [sorted(r) for r in drawn]     # low to high, to compare with the others
        musl.to_sql("stg_musl_la", conn, if_exists="replace", index=False)
    conn.execute("""CREATE TABLE IF NOT EXISTS stg_musl_la (draw_date TEXT, d1 INTEGER, d2 INTEGER, d3 INTEGER, d4 INTEGER,
                    d5 INTEGER, star_ball INTEGER, all_star_bonus INTEGER, jackpot REAL, cash_value REAL, next_date TEXT,
                    n1 INTEGER, n2 INTEGER, n3 INTEGER, n4 INTEGER, n5 INTEGER)""")
    pbcom["jackpot_usd"] = pbcom["jackpot"].map(dollars)
    pbcom["cash_usd"] = pbcom["cash_value"].map(dollars)
    pbcom.to_sql("stg_pbcom_la", conn, if_exists="replace", index=False)
    if "--no-states" not in sys.argv:
        for name, reader in (("stg_nd_la", read_nd), ("stg_wv_la", read_wv)):
            try:
                df = reader()
                if df.empty:
                    raise ValueError("no drawings found on the page")
                df.to_sql(name, conn, if_exists="replace", index=False)
                print(f"{name}: {len(df)} drawings, {df['draw_date'].min()} to {df['draw_date'].max()}")
            except Exception as e:                             # a state site problem must not stop the game
                print(f"{name}: not read this time ({e}); keeping what was there")
    for name in ("stg_nd_la", "stg_wv_la"):                   # the SQL expects both, even if empty
        conn.execute(f"""CREATE TABLE IF NOT EXISTS {name} (draw_date TEXT, n1 INTEGER, n2 INTEGER, n3 INTEGER, n4 INTEGER,
                         n5 INTEGER, star_ball INTEGER, all_star_bonus INTEGER, jackpot TEXT, jackpot_usd REAL)""")
    for name in SQL_FILES:
        run_sql_file(conn, SQL_DIR / name)
    n, first, last = conn.execute("SELECT COUNT(*), MIN(draw_date), MAX(draw_date) FROM la_draws").fetchone()
    print(f"{n} Lotto America drawings, {first} to {last}")
    for row in conn.execute("SELECT sources, COUNT(*) FROM la_draws GROUP BY 1 ORDER BY 1"):
        print(f"  sources {row[0]:12s} {row[1]}")
    flags = conn.execute("SELECT draw_date, reason FROM la_flag_errors ORDER BY draw_date").fetchall()
    print(f"{len(flags)} flagged" + "".join(f"\n  {d}  {r}" for d, r in flags[:20]))
    conn.close()
