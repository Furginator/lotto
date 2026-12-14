"""
List every video on the official Powerball and Mega Millions YouTube channels,
read the drawing date out of each title, and load them into lotto.db:
  data/raw/youtube/<game>.json  untouched API results (gitignored, like data/raw)
  stg_yt_videos                 staging: one row per video, all text
  cln_videos                    one row per video with its game, drawing and date
Then data/sql/draw_videos.sql picks one video per drawing.

Needs a YouTube Data API key in the YOUTUBE_API_KEY environment variable.
The key is never printed or saved anywhere else.
Robert Furuglyas 2026-12-14
In loving memory of Patricia Furuglyas
"""

# imports
import json
import os
import re
import urllib.parse
import urllib.request

import pandas as pd

from db import connect, run_sql_file
from ingest import DB_PATH, RAW_DIR, SQL_DIR

# constants
API = "https://www.googleapis.com/youtube/v3/playlistItems"
CHANNELS = {   # each channel's "uploads" playlist lists every video it has posted
    "powerball": "UUVIYpabA5_ec95kyEqq0uyw",       # @powerballofficial
    "mega_millions": "UUOKAdrQ0sKR9H1hi88RmQkA",   # @megamillions46
}
OUT_DIR = RAW_DIR / "youtube"
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
DASHED = re.compile(r"(\d{1,2})-(\d{1,2})-(\d{4})")           # 12-12-2026
YEAR_FIRST = re.compile(r"(?<!\d)((?:19|20)\d{2})(0[1-9]|1[0-2])(\d{2})(?!\d)")   # 20251122
PACKED = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{4})(?!\d)")     # 12122026
SPACED = re.compile(r"(?<!\d)(\d{1,2}) (\d{1,2}) (\d{4})")     # 12 12 2026
WORDED = re.compile(r"([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})")   # Sept 11, 2012


# functions
def list_uploads(playlist: str, key: str) -> list[dict]:
    """Every video in a channel's uploads playlist (50 per API call, 1 unit each)."""
    videos, token = [], None
    while True:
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
    """Which drawing the video shows: 'main', 'double_play', or None (not a drawing)."""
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
    conn = connect(DB_PATH)

    staged, cleaned = [], []
    for game, playlist in CHANNELS.items():
        videos = list_uploads(playlist, key)
        (OUT_DIR / f"{game}.json").write_text(json.dumps(videos, indent=1), encoding="utf-8")
        for v in videos:
            staged.append({"game": game, **v})
            date, drawing = title_date(v["title"]), title_drawing(game, v["title"])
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
