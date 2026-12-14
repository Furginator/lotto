"""
Read-only tools for looking at the lotto data and results: the functions an
AI advisor (through mcp_server.py) or a person can call. Nothing here writes.
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""

# imports
import random
import sqlite3

from experiments import load_experiments
from ingest import DB_PATH

# constants
GAMES = {
    # game: (gold view, rules table, bonus-ball limit column, bonus-ball name)
    "powerball": ("pb_draws", "pb_rules", "pb_max", "Powerball"),
    "mega_millions": ("mm_draws", "mm_rules", "mb_max", "Mega Ball"),
}
MAX_ROWS = 200        # most rows run_query will return
N_SHUFFLES = 500      # random repeats behind each p-value


# functions
def read_only() -> sqlite3.Connection:
    """Open lotto.db so that nothing can be changed, even by accident."""
    return sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)


def describe_data() -> str:
    """List every table and view with its columns and row count, plus each game's date range."""
    conn = read_only()
    lines = []
    objects = conn.execute(
        "SELECT name, type FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY type, name"
    ).fetchall()
    for name, kind in objects:
        columns = [row[1] for row in conn.execute(f'PRAGMA table_info("{name}")')]
        count = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        lines.append(f"{kind} {name} ({count} rows): {', '.join(columns)}")
    for game, (view, *_rest) in GAMES.items():
        first, last, with_order = conn.execute(
            f"SELECT MIN(draw_date), MAX(draw_date), SUM(d1 IS NOT NULL) FROM {view} WHERE drawing = 'main'"
        ).fetchone()
        lines.append(f"{game}: main drawings {first} to {last}, {with_order} with machine drop order")
    conn.close()
    return "\n".join(lines)


def run_query(sql: str) -> str:
    """Run one read-only SELECT (or WITH ... SELECT) and return up to MAX_ROWS rows as text."""
    if not sql.lstrip().lower().startswith(("select", "with")):
        return "Only SELECT queries are allowed."
    conn = read_only()
    try:
        cursor = conn.execute(sql)
        header = [d[0] for d in cursor.description]
        rows = cursor.fetchmany(MAX_ROWS + 1)
    except sqlite3.Error as error:
        return f"SQL error: {error}"
    finally:
        conn.close()
    lines = [" | ".join(header)] + [" | ".join(str(v) for v in row) for row in rows[:MAX_ROWS]]
    if len(rows) > MAX_ROWS:
        lines.append(f"... (stopped at {MAX_ROWS} rows)")
    return "\n".join(lines)


def list_experiments() -> str:
    """Every logged run, oldest first, failures included."""
    lines = []
    for e in load_experiments():
        scores = ", ".join(f"{k}={v}" for k, v in e["scores"].items())
        lines.append(f"{e['time']}  {e['name']}\n    scores: {scores}")
        if e.get("note"):
            lines.append(f"    note: {e['note']}")
        lines.append(f"    settings: {e['settings']}")
    return "\n".join(lines) if lines else "No experiments logged yet."


def current_rules(conn: sqlite3.Connection, game: str) -> tuple[str, int, int]:
    """(start_date, white_max, bonus_max) of the game's newest rule period."""
    _view, rules, bonus_col, _name = GAMES[game]
    return conn.execute(
        f"SELECT start_date, white_max, {bonus_col} FROM {rules} ORDER BY start_date DESC LIMIT 1"
    ).fetchone()


def chi_square(counts: list[int]) -> float:
    """How far counts are from perfectly even (0 = perfectly even)."""
    expected = sum(counts) / len(counts)
    return sum((c - expected) ** 2 / expected for c in counts)


def uniformity_test(game: str) -> str:
    """
    Does every ball come up equally often under the current rules?
    Compares the real unevenness with N_SHUFFLES simulated fair drawings.
    """
    if game not in GAMES:
        return f"Unknown game. Choose one of: {', '.join(GAMES)}"
    view, _rules, _col, bonus_name = GAMES[game]
    conn = read_only()
    start, white_max, bonus_max = current_rules(conn, game)
    rows = conn.execute(
        f"SELECT s1, s2, s3, s4, s5, pb FROM {view} WHERE drawing = 'main' AND draw_date >= ?",
        (start,),
    ).fetchall()
    conn.close()

    def counts_of(draws: list) -> tuple[list[int], list[int]]:
        whites, bonus = [0] * white_max, [0] * bonus_max
        for d in draws:
            for ball in d[:5]:
                whites[ball - 1] += 1
            bonus[d[5] - 1] += 1
        return whites, bonus

    real_w, real_b = counts_of(rows)
    rng = random.Random(0)
    sim_w, sim_b = [], []
    for _ in range(N_SHUFFLES):
        fake = [rng.sample(range(1, white_max + 1), 5) + [rng.randint(1, bonus_max)] for _ in rows]
        w, b = counts_of(fake)
        sim_w.append(chi_square(w))
        sim_b.append(chi_square(b))
    p_w = sum(s >= chi_square(real_w) for s in sim_w) / N_SHUFFLES
    p_b = sum(s >= chi_square(real_b) for s in sim_b) / N_SHUFFLES
    most = sorted(range(white_max), key=lambda i: -real_w[i])[:3]
    least = sorted(range(white_max), key=lambda i: real_w[i])[:3]
    return (
        f"{game}, rules since {start} ({len(rows)} drawings, whites 1-{white_max}, {bonus_name} 1-{bonus_max})\n"
        f"white balls: expected {len(rows) * 5 / white_max:.1f} each; "
        f"most {[(i + 1, real_w[i]) for i in most]}, least {[(i + 1, real_w[i]) for i in least]}; "
        f"p = {p_w:.3f}\n"
        f"{bonus_name}: expected {len(rows) / bonus_max:.1f} each; p = {p_b:.3f}\n"
        "p = share of simulated fair lotteries at least this uneven (small p, e.g. < 0.05, = suspicious)."
    )


def drop_order_test(game: str) -> str:
    """
    Do some balls tend to come out earlier or later than others?
    Compares real ball-vs-position counts with the drop order shuffled inside each drawing.
    """
    if game not in GAMES:
        return f"Unknown game. Choose one of: {', '.join(GAMES)}"
    view = GAMES[game][0]
    conn = read_only()
    rows = conn.execute(
        f"SELECT d1, d2, d3, d4, d5 FROM {view} WHERE drawing = 'main' AND d1 IS NOT NULL"
    ).fetchall()
    conn.close()
    rows = [[int(b) for b in r] for r in rows]

    def unevenness(draws: list[list[int]]) -> float:
        table: dict[int, list[int]] = {}
        for d in draws:
            for pos, ball in enumerate(d):
                table.setdefault(ball, [0] * 5)[pos] += 1
        return sum(chi_square(c) for c in table.values())

    real = unevenness(rows)
    rng = random.Random(0)
    sims = [unevenness([rng.sample(r, 5) for r in rows]) for _ in range(N_SHUFFLES)]
    p = sum(s >= real for s in sims) / N_SHUFFLES
    return (
        f"{game}: {len(rows)} drawings with drop order (all rule periods)\n"
        f"ball-vs-position unevenness {real:.0f}; shuffled typical {sorted(sims)[N_SHUFFLES // 2]:.0f}; "
        f"p = {p:.3f}\n"
        "p = share of shuffles at least this uneven (small p = some balls favour certain positions)."
    )
