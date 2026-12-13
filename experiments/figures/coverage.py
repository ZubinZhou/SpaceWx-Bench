"""Render the manuscript D1/D2 panels using the original paired-score routine.

Use the versioned scoring code in this source tree. The replay directory
supplies only the data and predictions for the historical roster.
"""

from argparse import ArgumentParser
from pathlib import Path
import sys

import numpy as np

R2 = Path(__file__).resolve().parents[2] / "benchmark" / "r2"
sys.path.insert(0, str(R2))
import paper_replay as replay  # noqa: E402
from paper_figure import BOOTSTRAP, SURYA  # noqa: E402


def draw_figure(directory, tasks):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    ink, neutral, blue, coral = "#1F2937", "#69778A", "#17638A", "#AE4F3F"
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8,
            "axes.labelsize": 8,
            "axes.titlesize": 9,
            "text.color": ink,
            "axes.labelcolor": ink,
            "xtick.color": ink,
            "ytick.color": ink,
            "pdf.fonttype": 42,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    fig = plt.figure(figsize=(7.2, 4.04))
    left, width = 0.183, 0.329
    bottoms = (0.627, 0.168)
    heights = (0.279, 0.257)
    for i, (task, title) in enumerate((("c1", r"(a) D1 at +72 h"), ("c2", "(b) D2 at +24 h"))):
        data = tasks[task]
        axis = fig.add_axes((left, bottoms[i], width, heights[i]))
        axis.set_title(title, loc="left", fontweight="bold", pad=8)
        common = data["surya_common"]["scores"]["pooled"]
        baseline = data["registered_baseline"]
        baseline_name = "Wind Ridge" if task == "c1" else "Scalar tree"
        scores = (
            data["public"]["scores"]["pooled"]["rmse_nt"][baseline],
            common["rmse_nt"][baseline],
            common["rmse_nt"][SURYA],
        )
        axis.plot([scores[1], scores[2]], [1, 0], color="#D0D9E4", linewidth=1.2, zorder=1)
        for val, y, color, marker in zip(scores, (2, 1, 0), (neutral, blue, coral), ("o", "o", "D")):
            axis.scatter(val, y, s=30, color=color, marker=marker, zorder=2)
            axis.annotate(
                f"{val:.3f}",
                (val, y),
                xytext=(6, 0),
                textcoords="offset points",
                va="center",
                color=color,
                fontsize=8,
            )
        axis.set_yticks(
            (2, 1, 0),
            [
                f"{baseline_name}\nall public origins",
                f"{baseline_name}\nshared origins",
                "Surya + scalars\nshared origins",
            ],
        )
        axis.tick_params(axis="y", length=0, pad=5)
        low, high = min(scores), max(scores)
        axis.set_xlim(low - 0.17 * (high - low), high + 0.28 * (high - low))
        if task == "c2":
            axis.set_xticks((20.2, 20.5, 20.8, 21.1, 21.4))
        axis.set_ylim(-0.46, 2.46)
        axis.spines[["left", "bottom"]].set_color("#D0D9E4")
        axis.spines["left"].set_visible(False)
        axis.grid(axis="x", color="#E8EDF2", linewidth=0.8)
        axis.set_axisbelow(True)
        delta = common["contrasts"][SURYA]
        lower, upper = delta["paired_intervals"][BOOTSTRAP[task]]["delta_rmse_ci95_nt"]
        fig.text(left + width / 2, bottoms[i] - 0.061, "RMSE (nT)", ha="center", va="top")
        info = f"Paired Δ {delta['delta_rmse_nt']:+.3f} nT   ·   95% CI [{lower:+.3f}, {upper:+.3f}]"
        fig.text(left, bottoms[i] - 0.105, info.replace("-", "−"), fontsize=7.1, va="top")

    coverage = fig.add_axes((0.667, 0.168, 0.292, 0.738))
    coverage.set_title("(c) Retained coverage", loc="left", fontweight="bold", pad=8)
    metrics = ("origins", "fast_wind_origins", "associated_dst_episodes")
    positions = np.asarray((2.6, 1.4, 0.2))
    for task, offset, color, label in (("c1", 0.18, blue, "D1"), ("c2", -0.18, coral, "D2")):
        items = [tasks[task]["coverage_retention"][key] for key in metrics]
        fractions = [item["fraction"] for item in items]
        coverage.barh(positions + offset, fractions, height=0.26, color=color, label=label)
        for y, value, item in zip(positions + offset, fractions, items):
            coverage.annotate(
                f"{item['common_n']:,}/{item['public_n']:,}",
                (value, y),
                xytext=(4, 0),
                textcoords="offset points",
                va="center",
                color=color,
                fontsize=7.6,
            )
    coverage.set_yticks(
        positions, ("All origins", "Fast wind\n≥550 km/s", "Associated\nDst episodes")
    )
    coverage.set_xlim(0, 1.06)
    coverage.set_ylim(-0.18, 3.2)
    coverage.set_xticks((0, 0.25, 0.5, 0.75, 1))
    coverage.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    coverage.tick_params(axis="y", length=0, pad=5)
    coverage.grid(axis="x", color="#E8EDF2", linewidth=0.8)
    coverage.set_axisbelow(True)
    coverage.spines[["left", "bottom"]].set_color("#D0D9E4")
    coverage.set_xlabel("Fraction of public cohort", labelpad=4)
    coverage.legend(
        loc="upper left",
        frameon=False,
        ncols=2,
        columnspacing=1,
        handlelength=1.1,
        borderaxespad=0.25,
        fontsize=8,
    )
    fig.savefig(directory / "coverage_bias.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(directory / "coverage_bias.png", dpi=300)
    plt.close(fig)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.run / "original"
    kit = root / "kit" / "r2"
    for name in ["predictions/prediction_manifest.json", "reports/c1.json", "reports/c2.json"]:
        if (R2 / name).read_bytes() != (kit / name).read_bytes():
            raise ValueError("Registered metadata changed: " + name)
    replay.ROOT = kit
    ref = root / "r2" / "references"
    report = replay.paper_report({k: ref / (k + "_reference.npz") for k in ("c1", "c2")})
    args.out.mkdir(exist_ok=True, parents=True)
    replay.write_csv(args.out / "coverage_bias.csv", report["tasks"])
    draw_figure(args.out, report["tasks"])


if __name__ == "__main__":
    main()
