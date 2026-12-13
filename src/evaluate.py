"""
Measures how well pure luck scores, to judge models against.
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""

# imports
from baselines import run_random
from dataset import TEST_START, VAL_START, load_draws, split_by_date

# constants
N_SEEDS = 1000

# entry point
if __name__ == "__main__":
    df = load_draws("main")
    rest, test = split_by_date(df, TEST_START)
    train, val = split_by_date(rest, VAL_START)

    white_scores = []
    pb_scores = []

    for seed in range(N_SEEDS):
        w, p = run_random(val, seed)
        white_scores.append(w)
        pb_scores.append(p)

    white_scores.sort()
    pb_scores.sort()

    low = int(N_SEEDS * 0.025)
    high = int(N_SEEDS * 0.975)

    print("white chance range: ", white_scores[low], "to ", white_scores[high])
    print("pb chance range: ", pb_scores[low], "to ", pb_scores[high])