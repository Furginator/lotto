"""
Baselines to compare trained models to.
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""

# imports
import random

import pandas as pd

from dataset import TEST_START, VAL_START, load_draws, split_by_date

# constants
WHITE_COUNT = 5
WHITE_MAX = 69
PB_MAX = 26
SEED = 20261212

# functions
def random_pick(rng: random.Random) -> tuple[set[int], int]:
    """Pick 5 different white balls and one Powerball at random."""
    whites = set(rng.sample(range(1, WHITE_MAX + 1), WHITE_COUNT))
    pb = rng.randint(1, PB_MAX)
    return whites, pb

def score(guess_whites: set[int], guess_pb: int,
          real_whites: set[int], real_pb: int) -> tuple[int, int]:
    """Return (white balls matched, 1 if the Powerball matched else 0)."""
    white_hits = len(guess_whites & real_whites)
    pb_hit = int(guess_pb == real_pb)
    return white_hits, pb_hit

def run_random(draws: pd.DataFrame, seed: int) -> tuple[float, float]:
    """Score one random guess per drawing; return (avg white matches, pb hit rate)."""
    rng = random.Random(seed)
    total_whites = 0
    total_pb = 0
    for row in draws.to_dict("records"):
        guess_whites, guess_pb = random_pick(rng)
        real_whites = {row["s1"], row["s2"], row["s3"], row["s4"], row["s5"]}
        w, p = score(guess_whites, guess_pb, real_whites, row["pb"])
        total_whites += w
        total_pb += p
    n = len(draws)
    return total_whites / n, total_pb / n

# entry point
if __name__ == "__main__":
    df = load_draws("main")
    rest, test = split_by_date(df, TEST_START)
    train, val = split_by_date(rest, VAL_START)

    whites, pb = run_random(val, SEED)
    print("drawings:", len(val))
    print("avg white matches: ", whites)
    print("pb hit rate: ", pb)