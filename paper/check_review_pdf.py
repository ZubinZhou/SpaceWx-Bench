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

REF = "e1c64a00e0e99bc4a651491918e0890ba0bd96d6bb7a449d83eef17291e6db08"
TITLE = "SpaceWx-Bench: When Do Forecast Updates Help?"
KEYS = (
    "/tree/main/experiments/pairs",
    "/blob/main/START.md",
    "/tree/main/experiments/checks",
    "/blob/main/experiments/checks/DESIGN.md",
    "https://github.com/zubin-zhou/SpaceWx-Bench",
    "/blob/main/REPRODUCE.md",
    "/blob/main/experiments/decisions/START.md",
    "/blob/main/experiments/linked/DESIGN.md",
    "/blob/main/experiments/linked/TRAIN.md",
    "/blob/main/experiments/transfer/ADAPTER.md",
    "/blob/main/kits/SpaceWx-Bench-Linked.zip",
    "/blob/main/kits/SpaceWx-Bench-Horizons.zip",
    "/blob/main/kits/SpaceWx-Bench-Increments.zip",
    "/blob/main/kits/SpaceWx-Bench-Lead-Audit.zip",
    "/blob/main/kits/SpaceWx-Bench-Records.zip",
    "/blob/main/kits/SpaceWx-Bench-Value.zip",
    "/blob/main/paper/Outages.html",
    "/tree/main/experiments/access",
    "/tree/main/experiments/alerts",
    "/tree/main/experiments/linked",
    "/tree/main/experiments/models",
    "/tree/main/experiments/onsets",
    "/tree/main/experiments/records",
    "/tree/main/experiments/thresholds",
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
        headings[name] = hits
        need(len(hits) == 1 and hits[0] <= (9 if name == "References" else 8), name)
    body = " ".join(" ".join(pages[:8]).split())
    body = re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", body)
    for text in (
        "Abstract", "783 of 804", "Delivery scenarios are simulated.",
        "Belgian", "Brier", "5,021", "58,161", "149,960", "147,800", "85,905",
        "11,592", "11,588", "1,004", "Outages.html", "python -IBS quick.py",
        "4,824", "31,608", "43,416", "Codex",
        "Elexon Limited copyright and database right 2026",
    ):
        need(text in body, "main content " + text)
    # Anchors test typesetting and sign preservation. The underlying numerical
    # identities are checked separately by the replay and the decision audits.
    copies = {
        "1.473": 1, "+0.307": 1, "+0.197": 1, "−0.330": 1, "+0.396": 1, "−0.060": 1, "−1.131": 2, "+0.049": 1, "−0.043": 1,
        "−0.044": 1, "+0.250": 1, "+0.136": 1, "+0.084": 1, "1,086": 1,
        "+0.078": 1, "−0.135": 1, "2,067": 1, "2,296": 1, "1.59": 1,
        "1.72": 1, "3.87": 1, "3.80": 1, "55.23%": 1, "75.02%": 1,
        "0.810": 1, "7.161": 1, "0.008": 1, "96.7%": 1, "5.865": 1,
        "0.195": 1, "5.064": 1, "6.060": 1, "88.5%": 1, "89.6%": 1,
        "10.40": 1, "3.25": 1, "8.01": 1, "2.58": 1, "2.92": 1,
        "13.11": 1, "0.87": 1, "4.29": 1, "0.91": 1, "0.23": 1,
        "9.93": 1, "15.49": 1, "4.05": 1, "6.56": 1, "−0.05": 1,
        "−0.01": 1, "0.228": 1, "31.93": 1, "33.70": 1, "5.30": 1,
    }
    signed = body.replace("-", "−")
    for number, minimum in copies.items():
        pattern = r"(?<![0-9])" + re.escape(number) + r"(?![0-9])"
        need(len(re.findall(pattern, signed)) >= minimum, "missing result " + number)
    level1 = [(t, p) for level, t, p in document.get_toc() if level == 1]
    main = [int(t.split()[0]) for t, p in level1 if p <= 8 and re.match(r"\d+ ", t)]
    need(main == list(range(1, 9)), "main sections 1 to 8")
    appendices = [t[0] for t, p in level1 if re.match(r"[A-P] ", t)]
    need(appendices == list("ABCDEFGHIJKLMNOP"), "appendix order A to P")
    numbers = Counter(int(x) for s in pages for x in re.findall(r"^\[(\d+)\]", s, re.M))
    need(numbers == Counter(range(1, 87)), "numbered references 1 to 86")
    captions = {}
    for label, total, inside in (("Figure", 9, 3), ("Table", 48, 5)):
        entries = [
            (int(x), i)
            for i, s in enumerate(pages, 1)
            for x in re.findall("^" + label + r" (\d+):", s, re.M)
        ]
        need(
            Counter(x for x, i in entries) == Counter(range(1, total + 1)),
            label + " captions",
        )
        need(all((i <= 8) == (x <= inside) for x, i in entries), label + " positions")
        captions[label] = dict(
            total=len(entries), in_main=sum(i <= 8 for x, i in entries)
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
                "python -IBS quick.py --files",
                "python -IBS claims.py",
                "python -B run.py output",
                "python -B replay.py",
                "python -B check.py",
                "python -IBS check.py demo --mode quick",
                "python -IB check.py rerun --mode replay",
                "python -IB check.py --full",
                "python -IB check.py --replay new-run",
            )
        ),
        "replay commands",
    )
    top = pages[0].partition("Abstract")[0]
    pending = bool(
        digest == REF
        or "@" not in top
        or re.search(
            r"authors?\s+pending|placeholder|anonymous|@example\.(org|net|com)",
            top,
            re.I,
        )
    )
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
        possible_placeholder=pending,
        result="inspect_layout"
        if issues
        else "complete_byline"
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
    return {"inspect_layout": 1, "complete_byline": 2, "layout_ok": 0}[result["result"]]


if __name__ == "__main__":
    raise SystemExit(main())
