"""
Plackett-Luce model: one weight per white ball, learned from the order the balls came out.
Each pick is made in proportion to the weights of the balls still in the machine.
Robert Furuglyas 2026-12-14
In loving memory of Patricia Furuglyas
"""

# imports
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.stats import chi2

from dataset import TEST_START, VAL_START, load_draws, split_by_date

# constants
ERA_START = "2015-10-07"   # 69 white balls since this date (see pb_rules)
WHITE_MAX = 69
WHITE_COUNT = 5
ORDER_COLUMNS = ["d1", "d2", "d3", "d4", "d5"]


# functions
def drawn_orders(df) -> np.ndarray:
    """Return an (n_draws, 5) array of ball indexes 0-68, in the order drawn."""
    df = df[df["draw_date"] >= ERA_START].dropna(subset=ORDER_COLUMNS)
    return df[ORDER_COLUMNS].to_numpy(dtype=int) - 1


def log_likelihood(theta: np.ndarray, orders: np.ndarray) -> tuple[float, np.ndarray]:
    """
    Total log-likelihood of the drawn orders, and its gradient.
    theta holds the log-weights: weight = exp(theta).
    """
    n = len(orders)
    in_machine = np.ones((n, WHITE_MAX), dtype=bool)
    rows = np.arange(n)
    total = 0.0
    grad = np.zeros(WHITE_MAX)
    for k in range(WHITE_COUNT):
        chosen = orders[:, k]
        # probability of each ball still in the machine (a softmax over the remaining balls)
        logits = np.where(in_machine, theta, -np.inf)
        top = logits.max(axis=1, keepdims=True)
        exp = np.exp(logits - top)
        log_norm = np.log(exp.sum(axis=1)) + top[:, 0]
        total += (theta[chosen] - log_norm).sum()
        grad += np.bincount(chosen, minlength=WHITE_MAX)
        grad -= (exp / exp.sum(axis=1, keepdims=True)).sum(axis=0)
        in_machine[rows, chosen] = False
    return total, grad


def fit(orders: np.ndarray) -> np.ndarray:
    """Find the log-weights that make the drawn orders most likely (centered so they average 0)."""
    result = minimize(
        lambda t: tuple(-x for x in log_likelihood(t, orders)),
        np.zeros(WHITE_MAX),
        jac=True,
        method="L-BFGS-B",
    )
    return result.x - result.x.mean()


def top_picks(theta: np.ndarray) -> set[int]:
    """The 5 heaviest balls, as ball numbers 1-69."""
    return set(int(i) + 1 for i in np.argsort(theta)[-WHITE_COUNT:])


# entry point
if __name__ == "__main__":
    drawing = sys.argv[1] if len(sys.argv) > 1 else "main"
    df = load_draws(drawing)
    rest, test = split_by_date(df, TEST_START)
    train, val = split_by_date(rest, VAL_START)
    train_orders = drawn_orders(train)
    val_orders = drawn_orders(val)
    equal = np.zeros(WHITE_MAX)

    print(f"drawing: {drawing}   train draws: {len(train_orders)}   val draws: {len(val_orders)}")

    # 1. fit the weights on the training years
    theta = fit(train_orders)
    weights = np.exp(theta)
    order = np.argsort(theta)
    print("\nheaviest balls (weight 1.00 = average):")
    for i in order[::-1][:8]:
        print(f"  ball {i + 1:2d}   weight {weights[i]:.3f}")
    print("lightest balls:")
    for i in order[:8]:
        print(f"  ball {i + 1:2d}   weight {weights[i]:.3f}")

    # 2. are the weights different from all-equal? (likelihood-ratio test, 68 free weights)
    ll_fit = log_likelihood(theta, train_orders)[0]
    ll_equal = log_likelihood(equal, train_orders)[0]
    stat = 2 * (ll_fit - ll_equal)
    p_value = chi2.sf(stat, WHITE_MAX - 1)
    print(f"\nlikelihood-ratio test on train: statistic {stat:.1f} on {WHITE_MAX - 1} df, p = {p_value:.3f}")

    # 3. do the training weights predict the validation year better than equal weights?
    gain = (log_likelihood(theta, val_orders)[0] - log_likelihood(equal, val_orders)[0]) / len(val_orders)
    print(f"validation: log-likelihood per draw vs equal weights: {gain:+.4f} (above 0 = weights helped)")

    # 4. play the 5 heaviest balls on every validation draw
    picks = top_picks(theta)
    hits = [len(picks & {b + 1 for b in row}) for row in val_orders]
    print(f"\nplaying the 5 heaviest {sorted(picks)} on validation:")
    print(f"  avg white matches: {np.mean(hits):.3f}   (random: {WHITE_COUNT * WHITE_COUNT / WHITE_MAX:.3f})")
