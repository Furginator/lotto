"""
List every video on the official Powerball and Mega Millions YouTube channels,
and the Fantasy 5 drawings on the Florida Lottery's channel,
read the drawing date out of each title, and load them into lotto.db:
  data/raw/youtube/<game>.json  untouched API results (gitignored, like data/raw)
  data/videos/fantasy5.csv      every Fantasy 5 drawing video found so far (tracked in git):
                                the API only reaches a channel's newest 20,000 videos and Florida
                                posts about 20 a day, so older ones have to be remembered here
  stg_yt_videos                 staging: one row per video, all text
  cln_videos                    one row per video with its game, drawing and date
Then data/sql/draw_videos.sql picks one video per drawing.

Needs a YouTube Data API key in the YOUTUBE_API_KEY environment variable.
One-time backfill of Fantasy 5 videos older than the 20,000 limit, from the channel's
Fantasy 5 playlists (they list every video, unlike search):
  python src/fetch_videos.py --backfill-fantasy5
The key is never printed or saved anywhere else.
Robert Furuglyas 2026-12-14
In loving memory of Patricia Furuglyas
"""

# imports
import json
import os
import re
import sys
import urllib.parse
import urllib.request

import pandas as pd

from db import connect, run_sql_file
from ingest import DATA_DIR, DB_PATH, RAW_DIR, SQL_DIR

# constants
API = "https://www.googleapis.com/youtube/v3/playlistItems"
CHANNELS = {   # each channel's "uploads" playlist lists every video it has posted
    "powerball": "UUVIYpabA5_ec95kyEqq0uyw",       # @powerballofficial
    "mega_millions": "UUOKAdrQ0sKR9H1hi88RmQkA",   # @megamillions46
    "fantasy5": "UUPm7mcdzUK9PjQtdGX4_Niw",        # @floridalottery (every Florida game: only Fantasy 5 is kept)
}
MAX_PAGES = {"fantasy5": 10}   # Florida: the newest 500 uploads (about 3 weeks); the archive keeps the rest
FL_PLAYLISTS = [   # the Florida channel's own Fantasy 5 playlists, for the one-time backfill
    "PLeIaregq2XflKyW1fFOf-bNtVhVQG3qv4",   # FANTASY 5
    "PLeIaregq2Xfl9J08vFBm-G-knRLRaumdK",   # FANTASY 5, LUCKY MONEY, and FLORIDA LOTTO Drawings
]
ARCHIVE = DATA_DIR / "videos" / "fantasy5.csv"
FANTASY5 = re.compile(r"\b(Fantasy\s*(5|Five)|Fan5|F5)\b", re.IGNORECASE)   # Fan5 Midday ..., Lotto Double F5 ..., Lucky Money & Fantasy 5 ...
OUT_DIR = RAW_DIR / "youtube"
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
DASHED = re.compile(r"(\d{1,2})-(\d{1,2})-(\d{4})")           # 12-12-2026
YEAR_FIRST = re.compile(r"(?<!\d)((?:19|20)\d{2})(0[1-9]|1[0-2])(\d{2})(?!\d)")   # 20251122
PACKED = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{4})(?!\d)")     # 12122026
SPACED = re.compile(r"(?<!\d)(\d{1,2}) (\d{1,2}) (\d{4})")     # 12 12 2026
WORDED = re.compile(r"([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})")   # Sept 11, 2012


# functions
def list_uploads(playlist: str, key: str, max_pages: int | None = None) -> list[dict]:
    """Every video in a channel's uploads playlist, newest first (50 per API call, 1 unit each)."""
    videos, token, pages = [], None, 0
    while max_pages is None or pages < max_pages:
        pages += 1
        params = {"part": "snippet,contentDetails", "playlistId": playlist, "maxResults": 50, "key": key}
        if token:
            params["pageToken"] = token
        with urllib.request.urlopen(f"{API}?{urllib.parse.urlencode(params)}", timeout=30) as resp:
            page = json.load(resp)
        for item in page["items"]:
            videos.append({
                "video_id": item["contentDetails"]["videoId"],
                "title": item["snippet"]["title"],
                "published": item["contentDetails"].get("videoPublishedAt") or item["snippet"]["publishedAt"],
            })
        token = page.get("nextPageToken")
        if not token:
            return videos
    return videos


def update_archive(videos: list[dict]) -> list[dict]:
    """Add newly found Fantasy 5 videos to data/videos/fantasy5.csv; return everything in it."""
    known = pd.read_csv(ARCHIVE, dtype=str) if ARCHIVE.exists() else pd.DataFrame(columns=["video_id", "title", "published"])
    new = pd.DataFrame([v for v in videos if FANTASY5.search(v["title"])], columns=["video_id", "title", "published"])
    merged = (pd.concat([known, new]).drop_duplicates("video_id", keep="last")
              .sort_values("published", ascending=False))
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(ARCHIVE, index=False, lineterminator="\n")
    print(f"fantasy5 archive: {len(merged)} videos ({len(merged) - len(known)} new)")
    return merged.to_dict("records")


def title_date(title: str) -> str | None:
    """Read the drawing date out of a video title; None if there isn't one."""
    if m := YEAR_FIRST.search(title):
        year, month, day = m.group(1), int(m.group(2)), int(m.group(3))
    elif m := DASHED.search(title) or PACKED.search(title) or SPACED.search(title):
        month, day, year = int(m.group(1)), int(m.group(2)), m.group(3)
    elif (m := WORDED.search(title)) and m.group(1)[:3].lower() in MONTHS:
        month, day, year = MONTHS[m.group(1)[:3].lower()], int(m.group(2)), m.group(3)
    elif m := re.search(r"([a-z]{3})-(\d{1,2})-(\d{4})", title.lower()):   # megadec-12-2009.mp4
        if m.group(1) not in MONTHS:
            return None
        month, day, year = MONTHS[m.group(1)], int(m.group(2)), m.group(3)
    else:
        return None
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    return f"{year}-{month:02d}-{day:02d}"


def title_drawing(game: str, title: str) -> str | None:
    """Which drawing the video shows: 'main', 'double_play', 'midday', 'evening', or None (not a drawing)."""
    if game == "fantasy5":
        if not FANTASY5.search(title):
            return None   # another Florida game
        return "midday" if "midday" in title.lower() else "evening"
    if "Xs & Os" in title:
        return None   # a different Powerball game show, not the drawing
    if game == "powerball" and title.startswith(("Double Play", "DP ")):
        return "double_play"
    return "main"


# entry point
if __name__ == "__main__":
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        raise SystemExit("Set the YOUTUBE_API_KEY environment variable first (see README).")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["--backfill-fantasy5"]:
        for playlist in FL_PLAYLISTS:
            update_archive(list_uploads(playlist, key))
        raise SystemExit(0)
    conn = connect(DB_PATH)

    staged, cleaned = [], []
    for game, playlist in CHANNELS.items():
        videos = list_uploads(playlist, key, MAX_PAGES.get(game))
        (OUT_DIR / f"{game}.json").write_text(json.dumps(videos, indent=1), encoding="utf-8")
        if game == "fantasy5":
            videos = update_archive(videos)
        for v in videos:
            staged.append({"game": game, **v})
            date, drawing = title_date(v["title"]), title_drawing(game, v["title"])
            if date and date > v["published"][:10]:   # a typo'd year ("Fantasy 5 08-02-2028", posted 2026-08-03)
                date = v["published"][:4] + date[4:]
            if date and drawing:
                cleaned.append({"game": game, "drawing": drawing, "draw_date": date, **v})
        print(f"{game}: {len(videos)} videos listed")

    pd.DataFrame(staged).astype(str).to_sql("stg_yt_videos", conn, if_exists="replace", index=False)
    pd.DataFrame(cleaned).to_sql("cln_videos", conn, if_exists="replace", index=False)
    print(f"{len(cleaned)} of {len(staged)} videos have a drawing date")

    run_sql_file(conn, SQL_DIR / "draw_videos.sql")
    for game, drawing, n in conn.execute(
        "SELECT game, drawing, COUNT(*) FROM draw_videos GROUP BY game, drawing ORDER BY game, drawing"
    ):
        print(f"draw_videos: {game} {drawing}: {n} drawings with a video")
    conn.close()
