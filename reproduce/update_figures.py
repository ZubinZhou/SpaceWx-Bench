"""Create the seven vector figures of the update study, using public files only."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch

from update_tables import Reader, ERAS, PHASES, need

INK = "#152D40"
MUTED = "#40586D"
GRID = "#D9E1E7"
BLUE = "#275A9E"
WARM = "#AF421C"
TEAL = "#006C62"
LIGHT = "#ECF3F7"
mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 7.5,
        "axes.labelsize": 7.5,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.edgecolor": GRID,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "xtick.major.pad": 3,
        "ytick.major.pad": 3,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "pdf.fonttype": 42,
        "pdf.compression": 9,
        "svg.hashsalt": "SpaceWxBench",
        "axes.unicode_minus": True,
    }
)


def text(f, x, y, s, size=7.5, color=INK, bold=False, **kw):
    f.text(
        x, y, s, fontsize=size, color=color, weight="bold" if bold else "normal", va="center", **kw
    )


def style(ax):
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.axvline(0, color=MUTED, linewidth=0.85, zorder=1)
    ax.spines["bottom"].set_visible(False)


def dot(ax, y, x, lo, hi, color, marker):
    ax.plot([lo, hi], [y, y], color=color, lw=1.2, solid_capstyle="round")
    ax.scatter(x, y, c=color, s=21, marker=marker, edgecolor="white", lw=0.5, zorder=3)


def signed(x, dec=3):
    return f"{x:+.{dec}f}".replace("-", "−")


def dst(r, companion, kp):
    with (companion / "forecasts/registered/predictions.csv").open(
        encoding="utf8", newline=""
    ) as fp:
        example = [
            row
            for row in csv.DictReader(fp)
            if row["task"] == "Dst" and row["target_utc"] == "2024-05-11T03:00:00Z"
        ]
    rows = sorted(example, key=lambda s: s["issue_utc"])
    need(
        [row["lead"] for row in rows] == ["72", "48", "24"]
        and rows[-1]["strict"] == ""
        and rows[-1]["gaps"] == "2",
        "Example hours",
    )
    c = r.one("registered/coverage", task="Dst", scope="aligned")
    f = plt.figure(figsize=(7.02, 2.48))
    text(f, 0.005, 0.955, "a   One Dst target, three issue times", 8.6, bold=True)
    text(f, 0.005, 0.873, "May 2024  ·  03 UTC each day  ·  forecasts in nT", 7.2, MUTED)
    a = f.add_axes([0.002, 0.42, 0.43, 0.38])
    a.set_xlim(-0.40, 3.45)
    a.set_ylim(-0.8, 1.26)
    a.axis("off")
    a.add_patch(
        FancyArrowPatch(
            (-0.15, 0), (3.34, 0), lw=1, color=MUTED, arrowstyle="-|>", mutation_scale=8
        )
    )
    for i, x in enumerate([0, 0.98, 1.96, 2.98]):
        color = [MUTED, TEAL, WARM, INK][i]
        a.text(
            x,
            0.80,
            f"May {i + 8}",
            color=INK,
            ha="center",
            va="center",
            fontsize=7.5,
            weight="bold",
        )
        a.text(
            x,
            0.43,
            ["+72 h", "+48 h", "+24 h", "Target"][i],
            ha="center",
            va="center",
            color=MUTED,
            fontsize=7,
        )
        symbol = ["o", "o", "X", "D"][i]
        a.scatter(x, 0, marker=symbol, s=38, c=color, edgecolor="white", linewidth=0.7, zorder=3)
        label = "Verify" if i == 3 else "Gap" if i == 2 else signed(float(rows[i]["strict"]), 2)
        a.text(x, -0.4, label, ha="center", va="center", color=color, weight="bold", fontsize=7.8)
    a.add_patch(
        FancyArrowPatch(
            (1.08, -0.10),
            (1.85, -0.10),
            lw=0.9,
            color=TEAL,
            connectionstyle="arc3,rad=-.70",
            arrowstyle="-|>",
            mutation_scale=7,
        )
    )
    text(f, 0.005, 0.406, "The +24 h tree lacks two input cells.", 7.3, INK)
    text(
        f,
        0.005,
        0.321,
        f"Reuse {signed(float(rows[1]['strict']), 2)} or route the gaps now ({signed(float(rows[2]['flex']), 2)}).",
        7.3,
        INK,
    )
    text(f, 0.005, 0.207, "All aligned 2023–25 decisions", 7.6, bold=True)
    parts = [
        (int(c["observed"]) - int(c["absent"]), "current"),
        (int(c["from48"]), "+48 h"),
        (int(c["from72"]), "+72 h"),
        (int(c["unresolved"]), "backup"),
    ]
    for (n, name), x in zip(parts, [0.005, 0.115, 0.214, 0.319]):
        text(f, x, 0.119, f"{n:,}", 8, TEAL if "+" in name else INK, True)
        text(f, x, 0.048, name, 7, MUTED)
    text(f, 0.45, 0.955, "b   Change in RMSE with reuse", 8.6, bold=True)
    text(f, 0.45, 0.873, "Relative to each current fallback  ·  negative favors reuse", 7.2, MUTED)
    ax = f.add_axes([0.666, 0.154, 0.253, 0.645])
    ax.set_xlim(-1.0, 0.8)
    ax.set_ylim(-0.65, 8.95)
    ax.set_xticks([-0.9, -0.6, -0.3, 0, 0.3, 0.6])
    ax.set_yticks([])
    style(ax)
    for g, (era, period) in enumerate(ERAS.items()):
        for j, (base, title, color, mark) in enumerate(
            [
                ("persistence", "Last", WARM, "o"),
                ("linear", "Ridge", BLUE, "s"),
                ("native", "Native", TEAL, "D"),
            ]
        ):
            y = 8.45 - 3.37 * g - j * 0.98
            s = r.one("rolling/contrasts", era=era, task="Dst", a="reuse_" + base, b="now_" + base)
            avg, lo, hi = [float(s[k]) for k in ["delta", "block_lo", "block_hi"]]
            dot(ax, y, avg, lo, hi, color, mark)
            if j == 1:
                ax.text(
                    -1.85,
                    y,
                    period.replace("--", "–"),
                    ha="center",
                    va="center",
                    weight="bold",
                    fontsize=7.2,
                )
            ax.text(-1.07, y, title, ha="right", va="center", color=color, fontsize=7)
            ax.text(1.34, y, signed(avg), ha="right", va="center", color=INK, fontsize=7.2)
    ax.tick_params(axis="x", labelsize=7)
    text(f, 0.79, 0.028, "RMSE difference (nT)", 7, MUTED, ha="center")
    return f


def kp_clock(r, companion, kp):
    def read(name):
        with (kp / "data-2026" / (name + ".csv")).open(encoding="utf8", newline="") as f:
            return [d for d in csv.DictReader(f) if d["target_utc"].startswith("2026-01-20")]

    forecast = read("updates")
    observed = read("observations")
    x = np.arange(0, 25, 3)
    cases = []
    f = plt.figure(figsize=(7.02, 2.37))
    text(f, 0.005, 0.951, "a   Kp on 20 January 2026", 8.7, bold=True)
    text(f, 0.507, 0.951, "b   When is a new forecast eligible?", 8.7, bold=True)
    a = f.add_axes([0.038, 0.19, 0.423, 0.603])
    for j, name, color, marker in [
        (2, "00:30", BLUE, "o"),
        (3, "12:30", WARM, "s"),
        (None, "GFZ", INK, "D"),
    ]:
        rs = observed if j is None else [v for v in forecast if v["cycle"] == str(j)]
        need(
            len(rs) == 8 and all(v["target_utc"] == o["target_utc"] for v, o in zip(rs, observed)),
            "January dates",
        )
        if j is not None:
            need(all(v["issued_utc"] == v["scheduled_utc"] for v in rs), "Late January issue")
        series = np.array([int(v["kp_thirds"]) for v in rs]) / 3
        cases.append(series)
        a.stairs(series, x, baseline=None, color=color, lw=1.25)
        a.plot(
            x[:-1] + 1.5, series, marker=marker, linestyle="none", color=color, ms=3.2, label=name
        )
    need((cases[0] < 5).all() and (cases[1] >= 5).all() and (cases[2] >= 5).all(), "Kp=5 changes")
    a.plot([0, 24], [5, 5], ls=(0, (3, 2)), lw=0.8, color=MUTED, zorder=0)
    a.set(xlim=(0, 24), ylim=(0.5, 9.2), xticks=x, yticks=[1, 3, 5, 7, 9])
    a.set_xlabel("UTC hour of the verifying bin")
    a.grid(axis="y", color=GRID, lw=0.5)
    a.set_axisbelow(True)
    a.legend(
        ncol=3,
        fontsize=7.1,
        bbox_to_anchor=(0.51, 1.03),
        loc="lower center",
        borderaxespad=0,
        frameon=False,
        handlelength=1,
        handletextpad=0.3,
        columnspacing=1.1,
    )
    text(f, 0.508, 0.852, "Full service  ·  last minus penultimate MAE", 7.3, MUTED)
    a = f.add_axes([0.688, 0.19, 0.245, 0.61])
    a.set_xlim(-42, 61)
    a.set_ylim(-0.5, 6.25)
    a.set_xticks([-40, -20, 0, 20, 40, 60])
    a.set_yticks([])
    style(a)
    for g, phase in enumerate(PHASES):
        for j, (minutes, desc, color, mk) in enumerate(
            [(0, "On time", BLUE, "s"), (1, "+1 min", TEAL, "o")]
        ):
            for label, panel, place in [(PHASES[phase], "all", g * 2.49)] + (
                [("Omit Jan 20", "without_Jan_20", 4.98)] if g == 1 else []
            ):
                row = r.one(
                    "wait/complete", phase=phase, minutes=minutes, subset=panel, new=3, old=2
                )
                y = 5.9 - place - j
                delta, lo, hi = [1000 * float(row[k]) for k in ("delta", "low", "high")]
                dot(a, y, delta, lo, hi, color, mk)
                if j == 0:
                    a.text(
                        -118,
                        y - 0.5,
                        label.replace("--", "–"),
                        ha="left",
                        va="center",
                        fontsize=7.2,
                        weight="bold",
                    )
                a.text(-45, y, desc, ha="right", va="center", fontsize=7, color=color)
                a.text(87, y, signed(delta, 1), ha="right", va="center", fontsize=7.1)
    a.tick_params(axis="x", labelsize=7)
    a.set_xlabel("Thousandths of Kp")
    return f


def recover(r, companion, kp):
    f = plt.figure(figsize=(7.02, 2.34))
    for g, (phase, title) in enumerate(
        [
            ("kp", "a   2023–25   ·   up to five of 560 missing files"),
            ("kp-2026", "b   2026   ·   two missing files"),
        ]
    ):
        text(f, 0.006 + 0.505 * g, 0.937, title, 8.45, bold=True)
        ax = f.add_axes([0.079 + 0.504 * g, 0.198, 0.406, 0.65])
        ax.set_ylabel("MAE gap (thousandths of Kp)", labelpad=2.3, fontsize=7.1)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, lw=0.5)
        ax.axhline(0, color=MUTED, ls=(0, (3, 3)), lw=0.95)
        for radius, offset, color, marker in [
            (9, -0.19, BLUE, "o"),
            (2, 0, WARM, "s"),
            (1, 0.19, TEAL, "D"),
        ]:
            n = 5 if g == 0 else 2
            for b in range(n + 1):
                row = r.one(
                    phase + "/availability", model="delayed", radius=radius, new=3, old=2, budget=b
                )
                lo, hi = [float(row[k]) * 1000 for k in ("lower", "upper")]
                ax.plot(
                    [b + offset, b + offset],
                    [lo, hi],
                    lw=1.3,
                    color=color,
                    marker=marker,
                    ms=3.1,
                    label=("All" if radius == 9 else f"±{radius}") if b == n else None,
                )
        ax.set(xticks=range(n + 1), xlim=(-0.5, n + 0.5), ylim=((-32, 50) if g == 0 else (-51, 5)))
        ax.set_xlabel("Number of missing files allowed to return")
        if g == 1:
            ax.legend(
                loc="lower left",
                ncol=3,
                frameon=False,
                handletextpad=0.3,
                handlelength=1,
                columnspacing=1.1,
            )
    return f


def vintages(r, companion, kp):
    """Read raw message rows, recover the loss curve and check the table's roots."""
    with (kp.parent / "vintages/messages.csv").open(encoding="utf8", newline="") as stream:
        messages = list(csv.DictReader(stream))
    slot = "2025-05-31T12:30:00Z"
    example = sorted(
        [m for m in messages if m["scheduled_utc"] == slot],
        key=lambda m: max(m["issued_utc"], m["stamp_utc"]),
    )
    need([m["status"] for m in example] == ["chosen", "retained", "revision"], "Versions")
    need([int(m["d2_kp00"]) for m in example] == [10, 23, 23], "Kp example")
    key = dict(task="D4", period="2023-25", minutes=5, cycle=3, a="dual", b="ncei", omit="none")
    result = r.one("vintages/ranges", **key)
    services = {}
    for m in messages:
        if m["scheduled_utc"]:
            services.setdefault(m["scheduled_utc"], []).append(m)
    from datetime import datetime, timedelta

    with (kp / "data/observations.csv").open(encoding="utf8", newline="") as stream:
        labels = {row["target_utc"]: int(row["kp_thirds"]) for row in csv.DictReader(stream)}
    scale = 3 * len(labels)
    fixed = 0
    extra = []
    for k, y in labels.items():
        target = datetime.fromisoformat(k[:-1])
        last = target.replace(hour=12, minute=30) - timedelta(days=1)
        due = (last + timedelta(minutes=5)).isoformat() + "Z"
        values = {}
        for j in range(4):
            s = (last - timedelta(hours=12 * j)).isoformat() + "Z"
            valid = [m for m in services.get(s, []) if max(m["issued_utc"], m["stamp_utc"]) <= due]
            for m in sorted(
                valid, key=lambda m: (max(m["issued_utc"], m["stamp_utc"]), m["archive"])
            ):
                v = int(m["d" + str(1 + j // 2) + "_kp" + k[11:13]])
                values.setdefault("dual", v)
                if m["archive"] == "ncei":
                    values.setdefault("ncei", v)
        if "dual" in values:
            fixed += abs(values["dual"] - y)
            if "ncei" in values:
                fixed -= abs(values["ncei"] - y)
            else:
                extra.append(y)

    def gap(x):
        return (fixed - np.abs(np.array(extra) - 3 * x).sum()) / scale

    left, right = [float(result[k]) for k in ("worse_left", "worse_right")]
    need(
        len(extra) == int(result["extra"]) and abs(gap(2) - float(result["default"])) < 1e-12,
        "Default replay",
    )
    need(abs(gap(left)) + abs(gap(right)) < 1e-12, "Curve roots")
    f = plt.figure(figsize=(7.02, 2.02))
    text(f, 0.005, 0.946, "a   One issue slot, three archived copies", 8.4, bold=True)
    text(
        f, 0.005, 0.846, "31 May 2025   ·   scheduled 12:30 UTC   ·   decide at 12:35", 7.15, MUTED
    )
    locs = [0.005, 0.19, 0.31, 0.45]
    for x, lab in zip(locs, ["Object", "Issued", "Archive", "Kp"]):
        text(f, x, 0.696, lab, 7.3, INK, True, ha="left" if x < 0.1 else "center")
    for y0 in [0.63, 0.295]:
        f.add_artist(
            mpl.lines.Line2D([0.005, 0.482], [y0, y0], transform=f.transFigure, lw=0.7, color=GRID)
        )
    for i, m in enumerate(example):
        col = TEAL if i == 0 else MUTED
        cells = [
            ["IEM first", "NCEI", "IEM later"][i],
            m["issued_utc"][11:16],
            m["stamp_utc"][11 : 19 if m["archive"] == "ncei" else 16],
            f"{int(m['d2_kp00']) / 3:.2f}",
        ]
        for x, lab in zip(locs, cells):
            text(f, x, 0.569 - 0.105 * i, lab, 7.5, col, i == 0, ha="left" if x < 0.1 else "center")
    text(f, 0.005, 0.197, "Only the first IEM copy qualifies at 12:35.", 7.4, TEAL, True)
    text(f, 0.005, 0.085, "NCEI alone carries the 00:30 forecast, also 3.33.", 7.25, MUTED)
    text(f, 0.522, 0.946, "b   Does a second archive lower error?", 8.4, bold=True)
    text(f, 0.522, 0.846, "2023–25   ·   final decision   ·   dual minus NCEI", 7.15, MUTED)
    ax = f.add_axes([0.59, 0.224, 0.39, 0.54])
    x = np.unique(np.r_[np.arange(0, 11) / 3, left, right])
    curve = np.array([gap(v) for v in x])
    ax.set(
        xticks=np.arange(7) * 0.5,
        xlim=(0, 10 / 3),
        ylim=(-0.104, 0.076),
        yticks=[-0.1, -0.05, 0, 0.05],
    )
    ax.tick_params(labelsize=6.95)
    ax.axvspan(left, right, zorder=0, color="#FBEDE7")
    ax.axhline(0, lw=0.75, color=MUTED)
    ax.plot(x, curve, color=INK, lw=1.5)
    ax.plot([left, right], [0, 0], "o", color="white", mec=WARM, mew=1.15, ms=4)
    ax.plot(2, gap(2), "o", color=WARM, ms=4)
    ax.text(2.09, gap(2) + 0.005, signed(gap(2)), color=WARM, fontsize=7.1, weight="bold")
    ax.text(
        (left + right) / 2, -0.026, "Dual has higher MAE", ha="center", color=WARM, fontsize=7.2
    )
    ax.text(
        (left + right) / 2, -0.052, f"{left:.3f} < backup < {right:.3f}", ha="center", fontsize=7.05
    )
    ax.set_xlabel("Constant Kp backup", labelpad=2)
    return f


def precision(r, companion, kp):
    f = plt.figure(figsize=(7.02, 2.47))
    text(f, 0.005, 0.952, "a   Which issue changes the score?", 8.6, bold=True)
    text(f, 0.005, 0.862, "NCEI   ·   2026   ·   last two issues", 7.25, MUTED)
    a = f.add_axes([0.066, 0.193, 0.358, 0.581])
    a.set_xlim(0, 32)
    a.set_ylim(-16, 41)
    a.set_xticks([0, 6, 12, 19, 24, 30])
    a.set_yticks([-10, 0, 10, 20, 30, 40])
    a.grid(axis="y", color=GRID, lw=0.6)
    a.axhline(0, color=MUTED, lw=0.8)
    a.axvline(19, color=MUTED, lw=0.7, ls=":")
    for mode, color, ls, label, y in [
        ("total", BLUE, "-", "Consecutive", 31),
        ("scheduled", WARM, "--", "Same time", 6),
    ]:
        data = r.all("precision/seconds", task="D4", period="2026", mode=mode, old=2, new=3)
        s = np.array([int(q["second"]) for q in data])
        z = np.array([int(q["recovered_sum"]) / int(q["denominator"]) * 1000 for q in data])
        need(np.array_equal(s, np.arange(60)) and len(set(z[24:])) == 1, "Second sweep")
        a.step(s, z, where="post", lw=1.45, color=color, ls=ls)
        a.text(0.3, y, label, color=color, size=6.75)
    a.text(20.1, 23, "19 s", color=BLUE, size=7, weight="bold")
    a.text(20.1, 15, "earlier issue\nchanges", size=6.8, color=MUTED)
    text(f, 0.012, 0.51, "MAE gap × 1,000", 7.1, MUTED, rotation=90, ha="center")
    text(f, 0.244, 0.037, "Seconds past the scheduled time", 7.3, MUTED, ha="center")
    text(f, 0.488, 0.952, "b   One time for both forecast days", 8.6, bold=True)
    text(f, 0.488, 0.862, "IEM   ·   2026   ·   consecutive 12:30 issues", 7.25, MUTED)
    spec = [
        ("D4", "Kp MAE", 1000, [-50, 0, 50, 100], (-65, 142)),
        ("D5", "Flare Brier", 1000, [-8, -4, 0], (-8.55, 1.75)),
    ]
    for j, (task, title, mul, ticks, limits) in enumerate(spec):
        key = dict(task=task, archive="iem", old=1, new=3, mode="total", period="2026")
        raw = r.one("precision/bounds", **key)
        days = r.one("precision/grouping", **key)
        factor = mul / int(raw["denominator"])
        xx = 0.573 + 0.228 * j
        text(f, xx + 0.091, 0.720, title + " × 1,000", 7.3, INK, True, ha="center")
        ax = f.add_axes([xx, 0.208, 0.19, 0.438])
        ax.set_xlim(*limits)
        ax.set_xticks(ticks)
        ax.tick_params(axis="x", labelsize=6.6)
        ax.set_ylim(-0.56, 2.56)
        ax.set_yticks([])
        style(ax)
        for y, lbl, row, p in [
            (2, "Cell", raw, "cells_"),
            (1, "Day", days, "day_"),
            (0, "File", raw, ""),
        ]:
            left, right = (int(row[p + q + "_sum"]) * factor for q in ("lower", "upper"))
            if j == 0:
                ax.text(
                    -0.10,
                    y,
                    lbl,
                    ha="right",
                    va="center",
                    size=7,
                    transform=ax.get_yaxis_transform(),
                )
            col = (TEAL if right < 0 else WARM) if y == 0 else MUTED
            ax.plot([left, right], [y, y], lw=1.6 if y == 0 else 1.0, color=col)
            ax.scatter([left, right], [y, y], marker="|", color=col, s=20, linewidth=1)
    text(f, 0.738, 0.035, "Later issue better to the left of zero", 7.1, MUTED, ha="center")
    return f


def aliases(r, companion, kp):
    """Two documented counterexamples chosen to display strict reversals."""
    f = plt.figure(figsize=(7.18, 1.98))
    april = dict(issue="2025-04-04", lag=1)
    sep = dict(issue="2026-09-04", lag=3)
    d1 = r.one("inverse/paths", **april, study="daypre")
    d2 = r.one("inverse/paths", **april, study="RSGA")
    d3 = r.one("inverse/paths", **sep, study="daypre")
    d4 = r.one("wire-constraints/wire_paths", **sep, product="DAYPRE")
    # Check both editions in the actual wire archive rather than assuming a match.
    with (kp.parent / "evening/editions.csv").open(encoding="utf8", newline="") as fp:
        versions = [
            x
            for x in csv.DictReader(fp)
            if x["product"] == "DAYPRE"
            and x["nominal_utc"][:10] == sep["issue"]
            and x["ap3"]
            and max(x["issued_utc"], x["wmo_utc"]) <= sep["issue"] + "T22:30:00Z"
        ]
    versions.sort(key=lambda x: max(x["issued_utc"], x["wmo_utc"]))
    need(
        len(versions) == 2
        and versions[0]["ap3"] == d4["daily"]
        and versions[1]["ap3"] == d3["daily"],
        "Mismatch with WMO archive",
    )
    for j, (heading, sub, good, bad, label, other) in enumerate(
        [
            ("a   Change the daily product", "4 Apr 2025   →   5 Apr", d1, d2, "daypre", "RSGA"),
            (
                "b   Change the DAYPRE version",
                "4 Sep 2026   →   7 Sep",
                d3,
                d4,
                versions[1]["issued_utc"][11:16],
                versions[0]["issued_utc"][11:16],
            ),
        ]
    ):
        need(
            good["base"] == bad["base"]
            and good["observed"] == bad["observed"]
            and good["target"] == bad["target"],
            "Unpaired example",
        )
        dx = 0.507 * j
        text(f, dx + 0.004, 0.940, heading, 8.8, INK, True)
        text(f, dx + 0.004, 0.811, sub + "    ·    issue → target", 7.2, MUTED)
        ax = f.add_axes([dx + 0.174, 0.206, 0.306, 0.535])
        ax.set_xlim(-1.55, 3.38)
        ax.set_xticks([-1, 0, 1, 2, 3])
        ax.set_ylim(-0.53, 2.53)
        ax.set_yticks([])
        style(ax)
        left = int(good["base"])
        seen = (int(good["observed"]) - left) / 24
        for y, a, name, c in [
            (2, bad, other, WARM),
            (1, good, label, BLUE),
            (0, good, "Revealed", TEAL),
        ]:
            if y:
                low = (int(a["lo"]) - left) / 24
                high = (int(a["hi"]) - left) / 24
                need(
                    low > 0 if y == 2 else low <= seen < 0 <= high,
                    "Example does not reverse the order",
                )
                ax.plot([low, high], [y, y], color=c, lw=1.8, solid_capstyle="butt")
                ax.scatter([low, high], [y, y], marker="|", s=46, lw=1.25, c=c)
                name += "   Ap " + a["daily"]
            else:
                ax.scatter([seen], [y], marker="D", s=22, c=c, zorder=4)
                ax.text(
                    seen - 0.18,
                    y,
                    signed(seen, 2),
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.3),
                    size=7.5,
                    weight="bold",
                    va="center",
                    ha="right",
                    color=c,
                )
            ax.text(
                -0.037,
                y,
                name,
                ha="right",
                va="center",
                transform=ax.get_yaxis_transform(),
                size=7.3,
                weight="bold" if not y else "normal",
                color=c,
            )
        text(f, dx + 0.305, 0.047, "Evening − backup MAE  (Kp)", 7.4, INK, ha="center")
    return f


def peak_value(r, companion, kp):
    """Break-even cost of including the earliest decision, holding later action rules fixed."""
    f = plt.figure(figsize=(7.08, 2.22))
    x = np.array([0.0, 1.0])
    for i, (p, title) in enumerate(
        (("2023-25", "a   2023–25"), ("2026", "b   January–September 2026"))
    ):
        left = 0.078 + 0.483 * i
        ax = f.add_axes((left, 0.228, 0.389, 0.596))
        text(f, left, 0.937, title, 8.7, INK, True)
        sides = []
        for product in ("GFZ", "DGD"):
            a = r.one("outlook/early", period=p, version="latest", truth=product)
            h = int(a["from0_event"])
            n = h + int(a["from0_quiet"])
            u = int(a["from48_event"]) / 2 + int(a["from24_event"])
            sides.append((h + u * x) / n)
            z = r.one(
                "outlook/losses",
                period=p,
                version="latest",
                truth=product,
                rule="first72",
                reference="first48",
                c="1/5",
                d="1/2",
            )
            need(
                abs(float(z["delta"]) - (n * 0.2 - h - 0.5 * u) / int(a["n"])) < 1e-11,
                "Break-even cost",
            )
        gfz, dgd = sides
        need(np.all(dgd > gfz), "Product order")
        ax.fill_between(x, 0, gfz, color="#CDE6E0")
        ax.fill_between(x, gfz, dgd, color="#F7E1D0")
        ax.fill_between(x, dgd, 1, color=LIGHT)
        ax.plot(x, gfz, lw=1.45, color=TEAL, zorder=3)
        ax.plot(x, dgd, lw=1.45, ls=(0, (3, 1.6)), color=WARM, zorder=3)
        ax.scatter(
            0.5,
            0.2,
            s=25,
            marker="o",
            edgecolor="white",
            lw=0.7,
            color=INK,
            zorder=5,
            clip_on=False,
        )
        ax.text(
            0.5, 0.773, "Skip the 72 h check", ha="center", va="center", fontsize=7.6, color=INK
        )
        ax.text(
            0.61,
            0.078,
            "Include the 72 h check",
            ha="center",
            va="center",
            fontsize=7.4,
            color="#005C53",
        )
        ax.text(
            0.925,
            dgd[0] * 0.075 + dgd[-1] * 0.925 + 0.093,
            "DGD",
            ha="center",
            fontsize=7.1,
            color=WARM,
            weight="bold",
        )
        ax.text(
            0.14,
            gfz[0] * 0.86 + gfz[-1] * 0.14 - 0.109,
            "GFZ",
            ha="center",
            fontsize=7.1,
            color="#005C53",
            weight="bold",
        )
        ax.set(xlim=(0, 1), ylim=(0, 1), xticks=np.arange(6) / 5, yticks=np.arange(6) / 5)
        ax.set_xlabel("Fraction of loss remaining at 24 h, d", labelpad=4)
        if i == 0:
            ax.set_ylabel("Cost per action, c", labelpad=4)
        ax.spines["left"].set_visible(True)
    return f


def build(companion, kp, out):
    reader = Reader(companion / "outputs")
    out.mkdir(parents=True, exist_ok=False)
    results = {}
    for name, fn in [
        ("reuse", dst),
        ("kp-clock", kp_clock),
        ("recover", recover),
        ("vintages", vintages),
        ("precision", precision),
        ("aliases", aliases),
        ("peak-value", peak_value),
    ]:
        reader.sources.clear()
        fig = fn(reader, companion, kp)
        p = out / (name + ".pdf")
        fig.savefig(
            p, metadata={"CreationDate": None, "ModDate": None, "Title": "SpaceWx-Bench • " + name}
        )
        results[name] = dict(
            pdf_sha256=sha256(p.read_bytes()).hexdigest(), tables=sorted(reader.sources)
        )
        plt.close(fig)
    results["aliases"]["extra"] = "experiments/evening/editions.csv"
    results["reuse"]["extra"] = "forecasts/registered/predictions.csv"
    results["vintages"]["extra"] = [
        "experiments/vintages/messages.csv",
        "experiments/kp/data/observations.csv",
    ]
    results["kp-clock"]["extra"] = "experiments/kp/data-2026/{updates,observations}.csv"
    print(json.dumps({"matplotlib": mpl.__version__, "figures": results}, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("companion", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--kp", type=Path, default=Path(__file__).resolve().parents[1] / "experiments/kp"
    )
    a = p.parse_args()
    build(a.companion, a.kp, a.out)
