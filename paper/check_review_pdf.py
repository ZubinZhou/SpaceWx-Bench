"""Inspect the review PDF for this edition only. Requires PyMuPDF.

This is an optional typesetting check independent of the numerical replay.
No network, manuscript upload or author information in the results.
It does not certify authorship, scientific quality or conference eligibility.
"""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

import pymupdf as pdf

REF = "f8872fbfedd23441424dfb2670a054f9da02d95dfe442143a7ce103f4d8c4d41"
TITLE = "SpaceWx-Bench: A Version-Linked Benchmark for Space Weather Forecasting and Warning Reliability"
KEYS = (
    "https://github.com/zubin-zhou/SpaceWx-Bench",
    "/blob/a6846c7855b6b54ca9c455c133c13b8210fdc198/SOURCES.md",
    "/blob/a6846c7855b6b54ca9c455c133c13b8210fdc198/docs/DATA_CARD.md",
    "/blob/a6846c7855b6b54ca9c455c133c13b8210fdc198/docs/RELEASE.md",
    "/blob/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/choice/CREDIT.md",
    "/blob/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/unified/decision/out/efficiency.csv",
    "/blob/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/unified/stability/out/tracking.csv",
    "/blob/a6846c7855b6b54ca9c455c133c13b8210fdc198/kits/SpaceWx-Bench-Start.zip",
    "/blob/a6846c7855b6b54ca9c455c133c13b8210fdc198/walkthrough.ipynb",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/atlas",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/atlas/archive",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/atlas/models",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/certify",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/certify/replay",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/certify/rosters",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/certify/tables",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/controls",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/replication",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/resource",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/resource/tests",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/unified/decision",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/unified/scope",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/unified/stability",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/unified/time",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/validation",
    "/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198/experiments/value",
)


def inspect(document, digest):
    if not document.is_pdf or document.needs_pass or len(document) < 1:
        raise ValueError("supply an unencrypted PDF")
    issues = []

    def need(value, reason):
        if not value:
            issues.append(reason)

    pages = [p.get_text() for p in document]
    need(" ".join((document.metadata.get("title") or "").split()) == TITLE, "edition")
    need(
        all(text.strip() and "??" not in text for text in pages),
        "blank pages or unresolved text",
    )
    sizes = [(p.rect.width, p.rect.height) for p in document]
    need(
        all(abs(x - 612) < 1 and abs(y - 792) < 1 for x, y in sizes), "letter page size"
    )
    need(
        all(
            x >= -0.1
            and y >= -0.1
            and w <= p.rect.width + 0.1
            and h <= p.rect.height + 0.1
            for p in document
            for x, y, w, h, *_ in p.get_text("blocks")
        ),
        "text outside media box",
    )
    fonts = {r[0] for p in document for r in p.get_fonts(full=True)}
    need(
        fonts and all(x and document.extract_font(x)[3] for x in fonts),
        "font embedding",
    )
    headings = {}
    for name in ("Conclusion", "Use of Generative AI", "Acknowledgments", "References"):
        hits = [
            i
            for i, s in enumerate(pages, 1)
            if name in {t.strip() for t in s.splitlines()}
        ]
        if name == "References":
            bookmark = [idx for level, label, idx in document.get_toc()
                        if level == 1 and label == name]
            hits = [idx for idx in hits if idx in bookmark]
        headings[name] = hits
        need(len(hits) == 1 and hits[0] <= (9 if name == "References" else 8), name)
    need(headings["References"] == [9], "exactly eight main pages")
    if not headings["References"]:
        raise ValueError("missing references")
    body = " ".join(" ".join(pages[:headings["References"][0]-1]).split())
    body = re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", body)
    for text in ("Abstract", "Actual delivery remains unknown.", "R1", "R2", "R3", "67,028", "13 chronological",
                 "D1", "D2", "D3", "D4", "D5", "D6", "D7", "Chronos-2", "0.367", "0.270", "1,203", "0.144",
                 "Hinge", "MLP", "Codex", "8,844", "17,688", "248", "2,943", "0.025", "7,841", "81.27%", "17,516", "33,935", "0.492", "0.259", "36 geomagnetic events", "LightGBM", "5,312", "0.104", "0.201", "9,648", "498", "771", "27-day", "28 of 110", "0.313", "0.095", "WeatherBench-X", "SpaceWx-Bench", "0.342", "980"):
        need(text in body, "main content " + text)
    need(all(n in " ".join(pages[9:]) for n in ("0.22596", "0.25008", "0.00017", "6,507", "1,765", "0.052%")), "appendix precision")
    need("Surya 1.0" in body and all(v in " ".join(pages[16:]) for v in ("0.1588","0.1444","21.616","16.693","4.015","3.533","Surya")), "Surya evidence")
    need(len(pages) == 20, "edition length")
    need("https://github.com/zubin-zhou/SpaceWx-Bench" in pages[0] and any(
        k.get("uri") == KEYS[0] for k in document[0].get_links()), "visible repository on page 1")
    level1 = [(t, p) for level, t, p in document.get_toc() if level == 1]
    main = [int(t.split()[0]) for t, p in level1 if p <= 8 and re.match(r"\d+ ", t)]
    need(main == list(range(1, 9)), "main sections 1 to 8")
    appendices = [t[0] for t, p in level1 if re.match(r"[A-P] ", t)]
    need(appendices == list("ABCDEFGHIJK"), "appendix order A to K")
    need(headings["References"] == [9], "references must start after main text")
    need([p for t, p in level1 if t.startswith("A ")] == [headings["References"][0] + 1], "appendix start")
    numbers = Counter(int(x) for s in pages for x in re.findall(r"^\[(\d+)\]", s, re.M))
    need(numbers == Counter(range(1, 45)), "numbered references 1 to 44")
    captions = {}
    for label, total, inside in (("Figure", 4, 4), ("Table", 11, 4)):
        entries = [
            (int(x), i)
            for i, s in enumerate(pages, 1)
            for x in re.findall("^" + label + r" (\d+):", s, re.M)
        ]
        need(
            Counter(x for x, i in entries) == Counter(range(1, total + 1)),
            label + " captions",
        )
        need(all((i < headings["References"][0]) == (x <= inside) for x, i in entries), label + " positions")
        captions[label] = dict(
            total=len(entries), in_main=sum(i < headings["References"][0] for x, i in entries)
        )
    names = document.resolve_names()
    links = [link for page in document for link in page.get_links()]
    internal = [k for k in links if k["kind"] in (pdf.LINK_GOTO, pdf.LINK_NAMED)]
    urls = [k["uri"] for k in links if k["kind"] == pdf.LINK_URI]
    need(all(any(t.endswith(k) for t in urls) for k in KEYS), "reproduction links")
    need(
        all(t.startswith(("http://", "https://", "mailto:")) for t in urls),
        "link scheme",
    )
    need(
        len(internal) > 0
        and all(
            0 <= k.get("page", -1) < len(pages)
            and (
                not k.get("nameddest")
                or names.get(k["nameddest"], {}).get("page") == k["page"]
            )
            for k in internal
        ),
        "internal destinations",
    )
    full = " ".join(" ".join(pages).split())
    need(
        all(
            cmd in full
            for cmd in (
                "python experiments/certify/run.py demo KP --out trial",
                "python experiments/certify/verify.py",
                "python experiments/unified/stability/check_lists.py .",
                "python experiments/unified/decision/clean.py . demo",
                "python benchmark.py core --out core",
                "python benchmark.py study --out scores",
                "python benchmark.py time --out time-out",
                "python experiments/reliability/replay.py trial-new",
                "python experiments/certify/checks.py",
                "python experiments/certify/reproduce.py rebuilt",
            )
        ),
        "replay commands",
    )
    need("python start.py --out first" in full and "python benchmark.py tables --out tables" in full, "copyable starter commands")
    need("–out" not in full and "–model" not in full and "–external" not in full, "CLI punctuation")
    top = pages[0].partition("Abstract")[0]
    has_contact = "@" in top
    placeholder = bool(re.search(
        r"authors?\s+pending|placeholder|anonymous|@example\.(org|net|com)",
        top, re.I,
    ))
    pending = placeholder or not has_contact
    if not placeholder:
        names_expected = ("Zhibin Zhou", "Yanjie Fu", "Yunlong Li", "Ziming Zou")
        offsets = [top.find(person) for person in names_expected]
        need(min(offsets) >= 0 and offsets == sorted(offsets), "author order")
        normalized = " ".join(top.split())
        need(normalized.count("National Space Science Center, Chinese Academy of Sciences") == 3
             and normalized.count("University of Macau") == 1, "affiliation counts")
        need("Corresponding author" in pages[0], "corresponding author note")
    return dict(
        sha256=digest,
        reference_preview=digest == REF,
        pages=len(pages),
        headings=headings,
        captions=captions,
        references=sum(numbers.values()),
        font_objects=len(fonts),
        internal_destinations=len(internal),
        uri_annotations=len(urls),
        issues=issues,
        possible_placeholder=placeholder,
        contact_listed=has_contact,
        result="inspect_layout"
        if issues
        else "confirm_contact"
        if pending
        else "layout_ok",
        manual_author_confirmation_required=True,
    )


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    a = p.parse_args()
    data = a.pdf.read_bytes()
    with pdf.open(stream=data, filetype="pdf") as document:
        result = inspect(document, sha256(data).hexdigest())
    print(json.dumps(result, indent=2))
    return {"inspect_layout": 1, "confirm_contact": 2, "layout_ok": 0}[result["result"]]


if __name__ == "__main__":
    raise SystemExit(main())
