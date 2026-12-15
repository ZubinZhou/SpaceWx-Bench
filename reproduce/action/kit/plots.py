"""Electronic manuscript figures. Use public study results with no hand-entered scores."""

from pathlib import Path
import argparse
import csv
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from matplotlib import get_data_path

p = argparse.ArgumentParser()
p.add_argument("results", type=Path)
p.add_argument("dest", type=Path)
args = p.parse_args()
args.dest.mkdir(parents=True, exist_ok=True)
fontdir = Path(get_data_path()) / "fonts" / "ttf"
for tag, f in [("regular", "DejaVuSans"), ("bold", "DejaVuSans-Bold")]:
    pdfmetrics.registerFont(TTFont(tag, str(fontdir / (f + ".ttf"))))
navy = "#14283E"
text = "#23384C"
mid = "#4B6071"
blue = "#005B80"
sky = "#DFEFF6"
red = "#A33F10"
pale = "#FBECE2"
grey = "#C7D2DA"
mint = "#DEEDE8"
teal = "#005B50"


def begin(name, w, h):
    global c
    c = canvas.Canvas(
        str(args.dest / (name + ".pdf")),
        pagesize=(w, h),
        pageCompression=1,
        invariant=1,
        pdfVersion=(1, 4),
        initialFontName="regular",
    )
    c.setCreator("SpaceWx-Bench")
    c.setAuthor("SpaceWx-Bench contributors")
    c.setTitle(name.replace("-", " ").title())
    c.setLineCap(1)


def txt(x, y, s, size=7.6, color=text, bold=False, align="left"):
    font = "bold" if bold else "regular"
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align](
        x, y, str(s)
    )


def line(x, y, xx, yy, color=grey, w=0.45, dash=None):
    c.setLineWidth(w)
    c.setStrokeColor(HexColor(color))
    c.setDash(dash or [])
    c.line(x, y, xx, yy)


def box(x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x, y, w, h, stroke=0, fill=1)


def dot(x, y, r, color, fill=True):
    c.setStrokeColor(HexColor(color))
    c.setFillColor(HexColor(color if fill else "#FFFFFF"))
    c.setLineWidth(1.05)
    c.setDash([])
    c.circle(x, y, r, stroke=1, fill=1)


def records(stem):
    with (args.results / (stem + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def toy():
    begin("two-reports", 240, 108)
    for offset, head, pairs, delta in [
        (0, "A   Opposing gains", ((3, -1), (-1, 3)), 0.5),
        (126, "B   Aligned gains", ((3, 3), (-1, -1)), -0.5),
    ]:
        txt(offset + 1, 99, head, 8.6, navy, True)
        line(offset + 1, 93, offset + 113, 93, navy, 0.7)
        centers = [offset + 50, offset + 75, offset + 100]
        for x, label in zip([offset + 15] + centers, ["File", "Near", "Far", "Sum"]):
            txt(x, 82, label, 7.5, mid, False, "center")
        for y, row, tag in zip((64, 47), pairs, ("1", "2")):
            txt(offset + 15, y + 2, tag, 8.1, navy, True, "center")
            for i, (x, v) in enumerate(zip(centers, (*row, sum(row)))):
                if i < 2:
                    box(x - 11.5, y - 2, 23, 16, sky if v > 0 else pale)
                txt(
                    x,
                    y + 2,
                    ("%+d" % v).replace("-", "−"),
                    8.5,
                    blue if v > 0 else red,
                    True,
                    "center",
                )
        line(offset + 1, 41, offset + 113, 41, navy, 0.5)
        txt(offset + 57, 27, "Worst mean gain", 7.8, mid, False, "center")
        txt(
            offset + 57,
            9,
            ("%+.1f" % delta).replace("-", "−"),
            13,
            blue if delta > 0 else red,
            True,
            "center",
        )
    c.save()


def curves():
    begin("anonymous", 505, 149)
    tab = records("month")
    line(0, 142, 14, 142, blue, 1.8)
    txt(19, 139, "Recorded links", 8, navy, True)
    line(105, 142, 119, 142, red, 1.6, [3, 2])
    txt(124, 139, "Worst matching within each month", 8, navy, True)
    box(311, 138, 12, 8, mint)
    txt(328, 139, "Conflicting decisions", 8, navy, True)
    for kind, offset, title, u, v, mag, ticks in [
        (
            "recent",
            0,
            "A   2024–Sep 2026    ·    981 reports",
            160,
            250,
            0.30,
            [160, 180, 200, 220, 240],
        ),
        (
            "earlier",
            256,
            "B   2015–Dec 2022    ·    2,880 reports",
            220,
            440,
            0.05,
            [220, 270, 320, 370, 420],
        ),
    ]:
        use = [r for r in tab if r["clock"] == kind and r["change"] == "H-to-H_plus"]
        a = next(int(r["k"]) for r in use if float(r["anonymous"]) <= 0)
        b = next(int(r["k"]) for r in use if float(r["linked"]) <= 0)
        lo, hi = offset + 34, offset + 246
        bottom, top = 24, 105

        def X(k):
            return lo + (k - u) * (hi - lo) / (v - u)

        def Y(x):
            return bottom + ((x + mag) / (2 * mag)) * (top - bottom)

        txt(offset + 1, 121, title, 8.7, navy, True)
        txt(lo, 109, "Minimum mean gain (sfu)", 7.3, mid)
        box(X(a), bottom, X(b) - X(a), top - bottom, mint)
        for t in [-0.2, -0.1, 0, 0.1, 0.2] if kind == "recent" else [-0.04, -0.02, 0, 0.02, 0.04]:
            s = ("%.2f" % t).replace("-", "−") if t else "0"
            txt(lo - 5, Y(t) - 2.5, s, 7.2, mid, False, "right")
            line(lo, Y(t), hi, Y(t), mid if t == 0 else grey, 0.65 if t == 0 else 0.35)
        for t in ticks:
            line(X(t), bottom, X(t), bottom - 2, mid)
            txt(X(t), bottom - 11, str(t), 7.4, mid, False, "center")
        line(lo, bottom, hi, bottom, grey, 0.65)
        txt((lo + hi) / 2, 1.5, "Maximum number of late reports", 7.6, text, False, "center")
        for label, color, dash in [("linked", blue, []), ("anonymous", red, [3, 2])]:
            points = [(X(int(r["k"])), Y(float(r[label]))) for r in use if u <= int(r["k"]) <= v]
            p = c.beginPath()
            p.moveTo(*points[0])
            for x, y in points[1:]:
                p.lineTo(x, y)
            c.setDash(dash)
            c.setLineWidth(1.5)
            c.setStrokeColor(HexColor(color))
            c.drawPath(p)
        line(X(a), Y(0), X(a), bottom + 16, red, 0.6)
        line(X(b), Y(0), X(b), top - 17, blue, 0.6)
        dot(X(a), Y(0), 2.0, red, False)
        dot(X(b), Y(0), 2.0, blue)
        txt(X(a), bottom + 7.5, str(a), 8.6, red, True, "center")
        txt(X(b), top - 13, str(b), 8.6, blue, True, "center")
    c.save()


def years():
    begin("yearly", 240, 165)
    r = records("gains")
    rows = [
        t
        for t in r
        if t["clock"] in ("earlier", "recent")
        and t["axis"] == "year"
        and t["change"] == "H-to-H_plus"
    ]
    rows.sort(key=lambda t: int(t["value"]))
    txt(0, 155, "Target", 7.4, mid, True)
    txt(0, 146, "year", 7.4, mid, True)
    txt(33, 155, "Reports needed (%)", 7.6, navy, True)
    txt(202, 155, "Gain", 7.4, mid, True, "right")
    txt(202, 146, "(sfu)", 7.4, mid, False, "right")
    txt(239, 155, "Files", 7.4, mid, True, "right")
    txt(239, 146, "(n)", 7.4, mid, False, "right")

    def X(q):
        return 37 + q * 2.05

    for t in [0, 20, 40, 60]:
        line(X(t), 17, X(t), 141, grey, 0.42)
        txt(X(t), 144, str(t), 6.9, mid, False, "center")
    for i, v in enumerate(rows):
        y = 135 - 10.7 * i - 4 * (i >= 8)
        if i == 8:
            line(0, y + 7, 239, y + 7, mid, 0.6)
        n = int(v["files"])
        a, b = [int(v[key]) for key in ("per_lead_erase", "file_erase")]
        txt(1, y - 2.4, v["value"] + ("*" if v["value"] in ("2022", "2026") else ""), 7.5, navy)
        line(X(a * 100 / n), y, X(b * 100 / n), y, navy, 1.05)
        dot(X(a * 100 / n), y, 1.8, red, False)
        dot(X(b * 100 / n), y, 1.55, blue)
        txt(202, y - 2.4, "%.3f" % float(v["nominal"]), 7.5, text, False, "right")
        txt(239, y - 2.4, n, 7.5, text, False, "right")
    dot(3, 9, 1.8, red, False)
    txt(9, 6.5, "Separate rosters", 7.2, text)
    dot(85, 9, 1.7, blue)
    txt(91, 6.5, "Whole files", 7.2, text)
    txt(239, 6.5, "* Partial year", 7.2, mid, False, "right")
    c.save()


def choices():
    begin("stream-choices", 240, 108)
    rank = ["Dst", "Kp", "entry", "occupancy"]
    selected = [
        t
        for t in records("d2-years")
        if (t["old"], t["new"], t["menu"]) == ("48", "24", "all") and t["year"] != "2026"
    ]

    def X(y):
        return 51 + (y - 1981) * 3.7

    txt(0, 98, "Selection cost", 7.6, navy, True)
    box(81, 98, 6, 6, blue)
    txt(91, 98, "Lower cost", 7.2, text)
    box(143, 99.5, 6, 3, red)
    txt(153, 98, "Higher cost", 7.2, text)
    box(207, 98, 6, 6, "#DCE3E9")
    txt(217, 98, "Same", 7.2, text)
    for year in [1981, 1990, 1997, 2005, 2015, 2025]:
        txt(X(year) + 1, 80, str(year), 7, mid, False, "center")
        line(X(year) + 1, 75, X(year) + 1, 77, mid)
    for i, k in enumerate(rank):
        y = 62 - 15 * i
        items = [t for t in selected if t["target"] == k]
        assert len(items) == 45
        txt(0, y + 2, [*rank[:2], "Entry", "Presence"][i], 7.8, navy)
        changed = 0
        for row in items:
            color = "#DCE3E9"
            if row["pick_scheduled"] != row["pick_complete"]:
                changed += 1
                color = blue if float(row["scheduled"]) < float(row["complete"]) else red
            box(
                X(int(row["year"])),
                y + (2.5 if color == red else 0),
                3.15,
                5 if color == red else 10,
                color,
            )
        txt(239, y + 2, changed, 7.7, navy, True, "right")
    line(X(1997) - 0.25, 13, X(1997) - 0.25, 74, navy, 0.7)
    txt(0, 2, "Cost compares calendar with complete-case selection.", 7.2, mid)
    c.save()


toy()
curves()
years()
choices()
