"""
Map how each ball swings above and below its expected count over time,
and break those swings into cycle lengths (a frequency spectrum).
Writes an interactive page to runs/swing_map.html.
Robert Furuglyas 2026-12-14
In loving memory of Patricia Furuglyas
"""

# imports
import json
import sqlite3
import webbrowser
from pathlib import Path

import numpy as np
from scipy.stats import binom, gamma, kurtosis

from ingest import DB_PATH

# constants
WHITE_MAX = 69
WINDOWS = {50: 10, 100: 10, 200: 20}   # window size (draws): step between windows
TAIL_BLOCK = 50                         # tail tracker: non-overlapping blocks of this many draws
TAIL_LEVELS = (2, 3)                    # count swings beyond +/-2 and +/-3
ERA_69_START = "2015-10-07"             # 69 white balls from this date (see pb_rules)
OUT_PATH = Path(__file__).resolve().parent.parent / "runs" / "swing_map.html"
TEMPLATE_PATH = Path(__file__).resolve().parent / "swing_map.html"


# functions
def load_main() -> tuple[list[str], np.ndarray, np.ndarray]:
    """Return draw dates, a (draws, 69) hit matrix, and each draw's white-ball count (white_max)."""
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("""
        SELECT p.draw_date, s1, s2, s3, s4, s5, r.white_max
        FROM pb_draws AS p
        JOIN pb_rules AS r
          ON p.draw_date BETWEEN r.start_date AND COALESCE(r.end_date, '9999-12-31')
        WHERE p.drawing = 'main'
        ORDER BY p.draw_date
    """).fetchall()
    conn.close()
    dates = [r[0] for r in rows]
    hits = np.zeros((len(rows), WHITE_MAX))
    for i, r in enumerate(rows):
        for ball in r[1:6]:
            hits[i, ball - 1] = 1
    white_max = np.array([r[6] for r in rows])
    return dates, hits, white_max


def swing_windows(hits, p, size: int, step: int) -> dict:
    """
    For each rolling window, each ball's count, expected count and z-score:
    z = (count - expected) / standard deviation. +/-1 and +/-2 are the chance brackets.
    """
    var = p * (1 - p)
    starts = range(0, len(hits) - size + 1, step)
    z, count, expect = [], [], []
    for s in starts:
        c = hits[s:s + size].sum(axis=0)
        e = p[s:s + size].sum(axis=0)
        v = var[s:s + size].sum(axis=0)
        eligible = (p[s:s + size] > 0).sum(axis=0) >= size / 2   # ball existed for most of the window
        zz = np.where(eligible & (v > 0), (c - e) / np.sqrt(np.where(v > 0, v, 1)), np.nan)
        z.append([None if np.isnan(x) else round(float(x), 2) for x in zz])
        count.append([int(x) for x in c])
        expect.append([round(float(x), 1) for x in e])
    return {"starts": list(starts), "z": z, "count": count, "expect": expect}


def spectrum(hits, p) -> dict:
    """
    Average power at each cycle length, over all 69 balls.
    Scaled so pure independent draws average exactly 1.0 at every cycle length.
    """
    x = hits - p                                  # each draw's surprise for each ball
    total_var = (p * (1 - p)).sum(axis=0)         # what independent draws would give
    power = np.abs(np.fft.rfft(x, axis=0)) ** 2 / total_var
    freqs = np.fft.rfftfreq(len(hits))            # cycles per draw
    keep = freqs > 0
    avg = power[keep].mean(axis=1)
    lo, hi = gamma(WHITE_MAX, scale=1 / WHITE_MAX).ppf([0.025, 0.975])  # 95% bracket for an average of 69
    return {
        "period": [round(float(1 / f), 2) for f in freqs[keep]],
        "power": [round(float(v), 3) for v in avg],
        "lo": round(float(lo), 3),
        "hi": round(float(hi), 3),
        "outside": round(float(((avg < lo) | (avg > hi)).mean()), 4),
    }


def tail_tracker(hits, p, start: int = 0) -> dict:
    """
    Walk forward through non-overlapping blocks, from draw number start, and keep a running count
    of extreme swings (beyond +/-2 and +/-3) next to the exact count independent draws would give.
    Ratio 1.0 = exactly as many extreme swings as independent draws produce.
    """
    k = np.arange(TAIL_BLOCK + 1)
    observed = {lv: 0 for lv in TAIL_LEVELS}
    expected = {lv: 0.0 for lv in TAIL_LEVELS}
    track = {str(lv): {"observed": [], "expected": []} for lv in TAIL_LEVELS}
    ends, z_all, m4_exp = [], [], []
    for t in range((len(hits) - start) // TAIL_BLOCK):
        s = slice(start + t * TAIL_BLOCK, start + (t + 1) * TAIL_BLOCK)
        for b in np.where((p[s] > 0).all(axis=0))[0]:
            ps = p[s][:, b].mean()
            sd = np.sqrt(TAIL_BLOCK * ps * (1 - ps))
            z = (hits[s][:, b].sum() - TAIL_BLOCK * ps) / sd
            zk = (k - TAIL_BLOCK * ps) / sd               # every count the block could have had
            pmf = binom.pmf(k, TAIL_BLOCK, ps)            # and its exact chance under independent draws
            z_all.append(z)
            m4_exp.append((pmf * zk ** 4).sum())
            for lv in TAIL_LEVELS:
                observed[lv] += abs(z) > lv
                expected[lv] += pmf[np.abs(zk) > lv].sum()
        ends.append(s.stop - 1)
        for lv in TAIL_LEVELS:
            track[str(lv)]["observed"].append(int(observed[lv]))
            track[str(lv)]["expected"].append(round(float(expected[lv]), 2))
    return {
        "block": TAIL_BLOCK,
        "ends": ends,
        "levels": track,
        "kurtosis": round(float(kurtosis(z_all)), 3),
        "kurtosis_expected": round(float(np.mean(m4_exp) - 3), 3),
        "kurtosis_se": round(float(np.sqrt(24 / len(z_all))), 3),
    }


def whole_history(hits, p) -> list[dict]:
    """One row per ball: count, expected and z over every draw it was in play."""
    c = hits.sum(axis=0)
    e = p.sum(axis=0)
    v = (p * (1 - p)).sum(axis=0)
    return [
        {"ball": b + 1, "count": int(c[b]), "expect": round(float(e[b]), 1),
         "z": round(float((c[b] - e[b]) / np.sqrt(v[b])), 2)}
        for b in range(WHITE_MAX)
    ]


# entry point
if __name__ == "__main__":
    dates, hits, white_max = load_main()
    balls = np.arange(1, WHITE_MAX + 1)
    # chance of each ball on each draw: 5 / white_max while it is in play, 0 before it existed
    p = np.where(balls[None, :] <= white_max[:, None], 5 / white_max[:, None], 0.0)

    data = {
        "dates": dates,
        "windows": {str(size): swing_windows(hits, p, size, step) for size, step in WINDOWS.items()},
        "spectrum": spectrum(hits, p),
        "tails": {
            "all": tail_tracker(hits, p),
            "era69": tail_tracker(hits, p, start=next(i for i, d in enumerate(dates) if d >= ERA_69_START)),
        },
        "balls": whole_history(hits, p),
    }
    page = TEMPLATE_PATH.read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(data, separators=(",", ":")))
    OUT_PATH.parent.mkdir(exist_ok=True)
    OUT_PATH.write_text(page, encoding="utf-8")

    s = data["spectrum"]
    print(f"draws: {len(dates)}  ({dates[0]} to {dates[-1]})")
    print(f"spectrum: {100 * s['outside']:.1f}% of cycle lengths outside the 95% bracket (chance alone: 5%)")
    for scope, tl in data["tails"].items():
        print(f"tail tracker [{scope}]: {len(tl['ends'])} blocks from {dates[tl['ends'][0] - TAIL_BLOCK + 1]}")
        for lv, tr in tl["levels"].items():
            obs, exp = tr["observed"][-1], tr["expected"][-1]
            print(f"  beyond +/-{lv}: {obs} real vs {exp:.1f} expected "
                  f"(ratio {obs / exp:.2f}, {(obs - exp) / np.sqrt(exp):+.2f} standard errors)")
        print(f"  tail heaviness: {tl['kurtosis']:+.3f} real vs {tl['kurtosis_expected']:+.3f} expected "
              f"(+/- {tl['kurtosis_se']})")
    print(f"written: {OUT_PATH}")
    webbrowser.open(OUT_PATH.as_uri())
