"""
Review station: watch a drawing's official video and record your own drop order.
Run it on the rig, then use the page it opens in your browser:
  python src/review.py
The queue lists drawings that have a video and no check from you yet, the
ones viewers have reported first. Records stay hidden until you save, so
your check is blind. Each save goes into verify_order (method 'human') and
is exported to data/sql/verify_order_data.sql right away.
Robert Furuglyas 2026-12-15
In loving memory of Patricia Furuglyas
"""

# imports
import json
import sqlite3
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from build_site import verify_status
from db import connect
from export_verify import COLUMNS, OUT_PATH, export
from ingest import DB_PATH

# constants
PORT = 8780
PAGE = Path(__file__).with_name("review.html")
GAMES = {   # game -> (draws view, clean table, extra filter for the clean table)
    "powerball": ("pb_draws", "cln_pb", "AND drawing = 'main'"),
    "mega_millions": ("mm_draws", "cln_mm", ""),
}


# functions
def has_table(conn: sqlite3.Connection, name: str) -> bool:
    """True if lotto.db has a table or view with this name."""
    return conn.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (name,)).fetchone() is not None


def queue(conn: sqlite3.Connection, game: str, only_reported: bool) -> list[dict]:
    """Drawings with a video and no owner check yet: most-reported first, then newest."""
    draws, _, _ = GAMES[game]
    reports = (
        "(SELECT COUNT(*) FROM viewer_reports AS r WHERE r.game = ? AND r.draw_date = d.draw_date AND r.counted = 1)"
        if has_table(conn, "viewer_reports") else "(SELECT 0 WHERE ? IS NOT NULL)"
    )
    rows = conn.execute(f"""
        SELECT d.draw_date, v.video_id, {reports} AS reports
        FROM {draws} AS d
        JOIN draw_videos AS v
            ON v.game = ? AND v.drawing = 'main' AND v.draw_date = d.draw_date
        LEFT JOIN verify_order AS o
            ON o.game = ? AND o.drawing = 'main' AND o.draw_date = d.draw_date
        WHERE d.drawing = 'main' AND o.draw_date IS NULL
        ORDER BY reports DESC, d.draw_date DESC
    """, (game, game, game)).fetchall()
    return [{"date": d, "video": v, "reports": n} for d, v, n in rows if n or not only_reported]


def drawing(conn: sqlite3.Connection, game: str, day: str) -> dict | None:
    """What you may see before checking: sorted numbers, bonus ball, video."""
    draws, _, _ = GAMES[game]
    row = conn.execute(f"""
        SELECT d.s1, d.s2, d.s3, d.s4, d.s5, d.pb, v.video_id
        FROM {draws} AS d
        LEFT JOIN draw_videos AS v
            ON v.game = ? AND v.drawing = 'main' AND v.draw_date = d.draw_date
        WHERE d.drawing = 'main' AND d.draw_date = ?
    """, (game, day)).fetchone()
    if row is None:
        return None
    return {"game": game, "date": day, "numbers": list(row[:5]), "bonus": row[5], "video": row[6],
            "checked": owner_check(conn, game, day) is not None}


def owner_check(conn: sqlite3.Connection, game: str, day: str) -> list[int] | None:
    """Your saved drop order for this drawing, if any."""
    row = conn.execute("""
        SELECT n1, n2, n3, n4, n5 FROM verify_order
        WHERE game = ? AND draw_date = ? AND drawing = 'main' AND method = 'human'
    """, (game, day)).fetchone()
    return list(row) if row else None


def reveal(conn: sqlite3.Connection, game: str, day: str) -> dict:
    """Everything on record for a drawing, shown after you've saved your check."""
    _, clean, extra = GAMES[game]
    sources = {src: list(balls) for src, *balls in conn.execute(f"""
        SELECT source, n1, n2, n3, n4, n5 FROM {clean}
        WHERE draw_date = ? AND ball_order = 'drawn' {extra}
    """, (day,))}
    reports: list[list[int]] = []
    if has_table(conn, "viewer_reports"):
        reports = [list(r) for r in conn.execute("""
            SELECT n1, n2, n3, n4, n5 FROM viewer_reports
            WHERE game = ? AND draw_date = ? AND counted = 1
        """, (game, day))]
    check = owner_check(conn, game, day)
    tally: dict[tuple, int] = {}
    for r in reports:
        tally[tuple(r)] = tally.get(tuple(r), 0) + 1
    return {"check": check, "sources": sources,
            "reports": [{"order": list(o), "count": n} for o, n in sorted(tally.items(), key=lambda t: -t[1])],
            "status": verify_status(sources, check, reports)}


def save_export(conn: sqlite3.Connection) -> None:
    """Keep data/sql/verify_order_data.sql in step with the database."""
    rows = conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM verify_order ORDER BY game, draw_date, drawing, method"
    ).fetchall()
    if rows:
        OUT_PATH.write_text(export(rows), encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    """The page plus a small JSON API, on localhost only."""

    def send_json(self, data, status: int = 200) -> None:
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/":
            body = PAGE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        game = q.get("game")
        if game not in GAMES:
            self.send_json({"error": "unknown game"}, 400)
            return
        conn = connect(DB_PATH)
        try:
            if url.path == "/api/queue":
                self.send_json(queue(conn, game, q.get("only") == "reported"))
            elif url.path == "/api/drawing":
                found = drawing(conn, game, q.get("date", ""))
                self.send_json(found or {"error": "no such drawing"}, 200 if found else 404)
            elif url.path == "/api/reveal":
                self.send_json(reveal(conn, game, q.get("date", "")))
            else:
                self.send_json({"error": "not found"}, 404)
        finally:
            conn.close()

    def do_POST(self) -> None:
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        game, day = data.get("game"), data.get("date", "")
        if game not in GAMES:
            self.send_json({"error": "unknown game"}, 400)
            return
        conn = connect(DB_PATH)
        try:
            found = drawing(conn, game, day)
            if found is None:
                self.send_json({"error": "no such drawing"}, 404)
                return
            if self.path == "/api/check":
                order = [int(b) for b in data.get("order", [])]
                if sorted(order) != sorted(found["numbers"]) or len(set(order)) != 5:
                    self.send_json({"error": "those aren't this drawing's five numbers"}, 400)
                    return
                conn.execute(f"""
                    INSERT OR REPLACE INTO verify_order ({', '.join(COLUMNS)})
                    VALUES (?, ?, 'main', 'human', ?, ?, ?, ?, ?, ?, ?, NULL)
                """, (game, day, *order, found["bonus"], date.today().isoformat()))
            elif self.path == "/api/undo":
                conn.execute("""
                    DELETE FROM verify_order
                    WHERE game = ? AND draw_date = ? AND drawing = 'main' AND method = 'human'
                """, (game, day))
            else:
                self.send_json({"error": "not found"}, 404)
                return
            conn.commit()
            save_export(conn)
            self.send_json(reveal(conn, game, day))
        finally:
            conn.close()

    def log_message(self, *args) -> None:
        pass   # keep the terminal quiet


# entry point
if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://localhost:{PORT}/"
    print(f"Review station at {url}  (Ctrl+C to stop)")
    print("After a session: python src/build_site.py, then commit data/sql/verify_order_data.sql and docs/")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
