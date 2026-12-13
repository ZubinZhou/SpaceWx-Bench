"""Offline example. The widest disagreement cannot decide the open comparison."""

from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benchmark"))
from decision_intervals import review  # noqa: E402


def example():
    forecasts = [
        [[400, 400], [400, 800]],  # x. B abstains.
        [[350, 450], [350, 450]],  # y. Both issue.
        [[400, 400], [400, 1000]],  # z. B abstains.
    ]
    targets = ["x", "y", "z"]
    answer = review(["A", "B"], forecasts, [np.nan, np.nan, 200], [1, 1, 1], [125, 1000], targets)
    assert answer["guaranteed"] == [None, "A"]
    assert answer["suggested"]["width"] == "x"
    assert answer["suggested"]["length"] == answer["suggested"]["empirical"] == "y"
    assert not answer["could_settle"]["width"]
    assert answer["suggested"]["median_margin"] == answer["suggested"]["separate_length"] == "y"
    assert len(answer["candidates"]) == 1
    low, high = answer["candidates"][0]["intervals"]
    assert low["upper"] < 400 < high["lower"]
    assert low["winners"] == ["A", "A"] and high["winners"] == ["B", "A"]
    print(
        "Width chooses x. Median and length choose y, the only target that could settle both rankings."
    )
    for v in (low, high):
        print("  ", v)
    # Dropping the one observed advantage changes the structural question.
    no = review(["A", "B"], forecasts[:2], [np.nan, np.nan], [1, 1], [125, 1000], targets[:2])
    assert no["status"] == "impossible_with_one"
    print("Without z there is no one-target solution.")


if __name__ == "__main__":
    example()
