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

REF = "f1865159bf4aaf8fcfa248e81775da4dce5267955a7334c7a2f7a26103cd9506"
TITLE = "SpaceWx-Bench: Stable Rankings Can Hide Missed Warnings"
KEYS = (
    "https://github.com/zubin-zhou/SpaceWx-Bench",
    "/tree/main/experiments/choice",
    "/tree/main/experiments/fair",
    "/blob/main/experiments/choice/CREDIT.md",
    "/blob/main/experiments/choice/DESIGN.md",
    "/blob/main/experiments/choice/EXTENSIONS.md",
    "/blob/main/experiments/choice/OPERATING.md",
    "/blob/main/kits/SpaceWx-Bench-Choice.zip",
    "/blob/main/paper/Protocols.pdf",
    "/blob/main/SOURCES.md",
    "/blob/main/docs/DATASETS.md",
    "/tree/main/experiments/boundary",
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
    body = " ".join(" ".join(pages[:headings["References"][0]-1]).split())
    body = re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", body)
    for text in (
        "Abstract", "Actual delivery remains unknown.", "Brier (Linear)", "D5", "28 to 21", "22 to 16", "1,143", "1,171,062", "9,046,048",
        "5%","Brier", "218,134", "294,312", "107,077", "108,598", "9,120", "27,873,721",
        "Kp", "Linear", "Hinge", "Residual", "Trees", "MLP", "Base",
        "python check.py", "24 settings", "Codex",
        "Elexon Limited copyright and database right 2026",
    ):
        need(text in body, "main content " + text)
    # Loose typesetting anchors. Use the replay for numerical checks.
    numbers_main = (
        "94,797,086", "45,189,129", "3,038,019", "2,435,987", "1,089,423",
        "0.128", "0.036", "0.270", "0.039", "0.134", "0.232", "1,521",
        "−0.407", "0.771", "−0.283", "0.515", "1,242", "1,227", "837",
        "819", "1,920", "396", "948", "423", "26", "24", "15", "13",
    )
    for number in numbers_main:
        pattern = r"(?<![0-9])" + re.escape(number) + r"(?![0-9])"
        need(re.search(pattern, body.replace("-", "−")), "missing result " + number)
    level1 = [(t, p) for level, t, p in document.get_toc() if level == 1]
    main = [int(t.split()[0]) for t, p in level1 if p <= 8 and re.match(r"\d+ ", t)]
    need(main == list(range(1, 9)), "main sections 1 to 8")
    appendices = [t[0] for t, p in level1 if re.match(r"[A-P] ", t)]
    need(appendices == list("ABC"), "appendix order A to C")
    need(headings["References"] in ([8], [9]), "references must start after main text")
    need([p for t, p in level1 if t.startswith("A ")] == [headings["References"][0] + 1], "appendix start")
    numbers = Counter(int(x) for s in pages for x in re.findall(r"^\[(\d+)\]", s, re.M))
    need(numbers == Counter(range(1, 39)), "numbered references 1 to 38")
    captions = {}
    for label, total, inside in (("Figure", 4, 4), ("Table", 8, 7)):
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
                "python experiments/boundary/check.py --full",
                "python replay.py --panel fixed-year25 --lost 175 535",
                "python compare.py --case third-run",
                "python reproduce.py --out rerun --jobs 3",
                "python entrant.py score --predictions p.csv --out mine",
                "python entrant.py joint --predictions p.csv --out w",
                "python experiments/fair/rebuild.py --out study",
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
