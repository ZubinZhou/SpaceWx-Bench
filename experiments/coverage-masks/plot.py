"""Plot anchor coverage effects from a completed mask replay."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    tasks = json.loads(args.report.read_bytes())["tasks"]
    rows = ["Observed coverage", "Uniform random", "Same issue years",
            "Same years, speed and activity", "Shift gaps within year"]
    designs = ["uniform", "year", "year_speed_activity", "year_circular_shift"]
    colors = ["#90391e"] + ["#27596f"] * 4
    fig, axes = plt.subplots(1, 2, figsize=(8.7, 2.75), sharey=True)
    for axis, task, title in zip(axes, ["c1", "c2"], ["C1  ·  Wind field", "C2  ·  Dst"]):
        report = tasks[task]
        anchor = report["registered_anchor"]
        observed = report["actual"][anchor]
        values = [(observed["effect"], observed["effect_ci95"])]
        for design in designs:
            simulated = report["simulated"][design]["methods"][anchor]["effect"]
            values.append((simulated["mean"], simulated["central95_draws"]))
        for row, ((value, (lo, hi)), color) in enumerate(zip(values, colors)):
            axis.errorbar(value, row, xerr=[[value - lo], [hi - value]], fmt="o",
                          color=color, capsize=3, linewidth=1.25, markersize=4)
        axis.axvline(0, color="#828282", linewidth=.9, dashes=[2, 2])
        axis.set_xlim(-2.2, 1.9)
        axis.set_yticks(range(len(rows)), rows)
        axis.set_title(title, loc="left", weight="bold", fontsize=11)
        axis.grid(axis="x", color="#e5e5e5", linewidth=.5)
        axis.tick_params(axis="both", labelsize=9)
        axis.spines[["top","right"]].set_visible(False)
    axes[0].invert_yaxis()
    fig.supxlabel("Reference RMSE on retained issues minus RMSE on all issues (nT)", y=.155, fontsize=10)
    fig.text(.04, .06, "Observed: 95% time-block bootstrap interval. Simulations: mean and central 95% of 4,000 masks.", fontsize=8)
    fig.subplots_adjust(left=.27, right=.99, top=.85, bottom=.35, wspace=.14)
    fig.savefig(args.out, bbox_inches="tight", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)

if __name__ == "__main__":
    main()
