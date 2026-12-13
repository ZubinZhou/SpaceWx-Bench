"""Analytic and randomized checks for the absolute-error gap utility."""
from itertools import product
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benchmark"))
from absolute_bounds import absolute_bounds


def check(ok, message):
    if not ok:
        raise ValueError(message)


def run():
    # Sharing a target removes the entire range for two cancelling terms.
    u = dict(a=[0, 5], b=[5, 0], weights=[0.5, 0.5], y=[np.nan, np.nan])
    for ids, expected in ((["t", "t"], (0., 0.)), (["t", "s"], (-5., 5.))):
        got = absolute_bounds(**u, target_ids=ids)
        check((got["lower"], got["upper"]) == expected, "Shared target cancellation")
    # An interior knot can be more informative than either interval edge.
    knot = absolute_bounds([1, 1], [0, 2], u["y"], u["weights"], ["k", "k"], (0., 2.))
    check((knot["lower"], knot["upper"]) == (-1., 0.), "Interior optimum")
    known = absolute_bounds([0], [1], [-10], [1], limits=(2, 9))
    check(known["lower"] == known["upper"] == -1. and known["winner"] == "A", "Known value changed")
    check(absolute_bounds([1], [0], [1.e24], [1])["lower"] == -1., "Cancellation in tail")
    invalid = [
        dict(a=[np.nan, 1]), dict(b=[np.inf, 0]), dict(y=[np.inf, np.nan]),
        dict(weights=[1.1, -0.1]), dict(weights=[0.5, 0.6]), dict(weights=[np.nan, 0.5]),
        dict(target_ids=["one"]), dict(target_ids=["", "b"]), dict(a=[0]),
        dict(target_ids=["x", "x"], y=[1, 2]), dict(target_ids=["x", "x"], y=[1, np.nan]),
        dict(limits=(2., 1.)), dict(limits=(np.nan, 1.)), dict(limits=(np.inf, np.inf))]
    for bad in invalid:
        try:
            absolute_bounds(**{**u, **bad})
        except ValueError:
            continue
        raise AssertionError(bad)
    # All breakpoints are integers, so enumeration over a grid covering both
    # tails gives an exact independent answer, including any flat segment.
    rng = np.random.default_rng(42017)
    cases = 0
    for limits in (None, (0, None), (-3, 3), (1, 1), (None, -1), (8, 12)):
        low = -6 if not limits or limits[0] is None else limits[0]
        high = 6 if not limits or limits[1] is None else limits[1]
        grid = np.array(list(product(range(low, high+1), repeat=2)))
        for _ in range(120):
            a, b = rng.integers(-5, 6, size=(2, 7))
            w = rng.uniform(.01, 1., size=7)
            w /= w.sum()
            labels = [0, 1, 2, *rng.integers(0, 3, size=4)]
            obs = rng.integers(-7, 8)
            y = np.array([np.nan, np.nan, obs])[labels]
            got = absolute_bounds(a, b, y, w, labels, limits)
            fill = np.column_stack([grid, np.full(len(grid), obs)])[:, labels]
            gaps = (np.abs(a-fill) - np.abs(b-fill)) @ w
            check(abs(got["lower"]-gaps.min()) < 1.e-12 and abs(got["upper"]-gaps.max()) < 1.e-12,
                  "Enumeration mismatch")
            cases += 1
    return dict(enumerated=cases, analytic=5, rejected=len(invalid))


if __name__ == "__main__":
    print(run())
