"""Draw the conditional decision and transfer results from summary.csv."""

import argparse
from pathlib import Path
import csv
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

INK = "#163148"
GRAY = "#DCE6EC"
DARK = "#51687D"
BLUE = "#44658D"
TEAL = "#007469"
GOLD = "#AF461F"


def draw(source, out):
    with source.open(encoding="utf8") as f:
        rows = {
            (r["panel"], r["phase"]): {k: int(v) for k, v in r.items() if v.isdigit()}
            for r in csv.DictReader(f)
            if r["days"] == "0" and r["spec"] == "base" and r["sample"] == "all"
        }
    p = rows["D3", "00"]
    total = p["unresolved"]
    if total != 443 or p["windows"] != 3308:
        raise ValueError("Check the panel summary")
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": INK,
            "axes.labelcolor": DARK,
            "xtick.color": DARK,
            "ytick.color": DARK,
            "font.size": 11,
            "pdf.fonttype": 42,
        }
    )
    fig, (a, b) = plt.subplots(1, 2, figsize=(11.8, 3.68), gridspec_kw={"width_ratios": (1, 1.23)})
    fig.subplots_adjust(left=0.171, right=0.971, bottom=0.19, top=0.785, wspace=0.52)
    for axis in (a, b):
        axis.spines[:].set_visible(False)
        axis.tick_params(axis="both", length=0, pad=5)
        axis.set_axisbelow(True)
        axis.grid(axis="x", color=GRAY, linewidth=0.7)
    a.set_title("(a)  D3 at 00 UTC", loc="left", fontsize=13, weight="bold", pad=23)
    labels = [
        "Unresolved",
        "Possible for some value",
        "Best in hindsight",
        "Visible distribution",
        "Interval length",
        "Width reduction",
    ]
    values = [total, total - p["impossible"], p["hindsight"], p["empirical"], p["length"], p["width"]]
    colors = [GRAY, "#B0C1CE", DARK, TEAL, BLUE, GOLD]
    for i, (q, col) in enumerate(zip(values, colors)):
        a.barh(5 - i, q, height=0.64, color=col)
        a.text(q + 8, 5 - i, str(q), va="center", fontsize=11, weight="bold")
    a.set_yticks(range(6), labels[::-1])
    a.set_xticks([0, 100, 200, 300, 400])
    a.set_xlim(0, 520)
    a.set_ylim(-0.6, 5.6)
    a.set_xlabel("Verification outages (windows)", labelpad=8)
    b.set_title("(b)  Share of attainable decisions", loc="left", fontsize=13, weight="bold", pad=23)
    groups = [("D3", "00"), ("D3", "others"), ("wind", "grid"), ("dst", "grid")]
    names = ["D3  00 UTC", "D3  other hours", "D1  Wind", "D2  Dst"]
    colors = [GOLD, BLUE, TEAL]
    for i, key in enumerate(groups):
        r = rows[key]
        for j, k in enumerate(["width", "length", "empirical"]):
            val = 100 * r[k] / r["hindsight"]
            h = 3 - i + (1 - j) * 0.225
            b.barh(h, val, color=colors[j], height=0.18)
            b.text(val + 1.2, h, f"{val:.1f}", va="center", fontsize=9.3)
    b.set_xlim(0, 115)
    b.set_xticks([0, 25, 50, 75, 100])
    b.set_ylim(-0.5, 3.5)
    b.set_yticks(
        range(4), [f"{name}\n({rows[k]['hindsight']:,})" for k, name in zip(groups, names)][::-1]
    )
    b.set_xlabel("Gains / best possible count in hindsight (%)", labelpad=8)
    b.legend(
        handles=[
            Patch(color=c, label=name)
            for c, name in zip(colors, ("Width", "Length", "Visible distribution"))
        ],
        frameon=False,
        ncol=3,
        loc="upper left",
        borderaxespad=0,
        bbox_to_anchor=(-0.01, 1.105),
        fontsize=9.4,
        handletextpad=0.4,
        columnspacing=1,
        handlelength=1.1,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix(".pdf"), metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(out.with_suffix(".png"), dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--summary", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    draw(a.summary, a.out)
