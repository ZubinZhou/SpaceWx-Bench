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

REF = "0059f444cb0afb341b8baf0a25c520265ab672059e0e8734cacb5e85f30699ca"
TITLE = "SpaceWx-Bench: Stable Rankings Can Hide Missed Warnings"
KEYS = (
    "https://github.com/zubin-zhou/SpaceWx-Bench",
    "/tree/main/experiments/choice",
    "/blob/main/experiments/choice/CREDIT.md",
    "/blob/main/experiments/choice/DESIGN.md",
    "/blob/main/experiments/choice/EXTENSIONS.md",
    "/blob/main/experiments/choice/OPERATING.md",
    "/blob/main/kits/SpaceWx-Bench-Choice.zip",
    "/blob/main/paper/Protocols.pdf",
    "/blob/main/SOURCES.md",
    "/blob/main/docs/DATASETS.md",
    "/tree/main/experiments/stressnet/orders",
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
        "Abstract", "Actual delivery remains unknown.", "28 to 21", "22 to 16",
        "5%","Brier", "16,995", "144,153", "13,873", "27,873,721",
        "Kp", "Linear", "Hinge", "Residual", "Trees", "MLP", "Base",
        "python replay.py", "python compare.py", "Codex",
        "Elexon Limited copyright and database right 2026",
    ):
        need(text in body, "main content " + text)
    # Loose typesetting anchors. Use the replay for numerical checks.
    numbers_main = (
        "94,797,086", "45,189,129", "94,652,933", "45,175,256", "51,393,020",
        "19,308,038", "52.3346", "52.3462", "35.9873", "36.0027",
        "0.0116", "0.0154", "34,874", "218,791", "432,293", "−0.407", "−0.283", "0.771",
        "0.515", "1,230", "1,155", "993", "930", "147", "150", "1,920",
        "1,771", "0.487", "1.630", "0.826", "0.900", "0.696",
    )
    for number in numbers_main:
        pattern = r"(?<![0-9])" + re.escape(number) + r"(?![0-9])"
        need(re.search(pattern, body.replace("-", "−")), "missing result " + number)
    level1 = [(t, p) for level, t, p in document.get_toc() if level == 1]
    main = [int(t.split()[0]) for t, p in level1 if p <= 8 and re.match(r"\d+ ", t)]
    need(main == list(range(1, 10)), "main sections 1 to 9")
    appendices = [t[0] for t, p in level1 if re.match(r"[A-P] ", t)]
    need(appendices == list("ABCDEF"), "appendix order A to F")
    need(headings["References"] == [9], "references must start after main text")
    need([p for t, p in level1 if t.startswith("A ")] == [10], "appendix start")
    numbers = Counter(int(x) for s in pages for x in re.findall(r"^\[(\d+)\]", s, re.M))
    need(numbers == Counter(range(1, 38)), "numbered references 1 to 37")
    captions = {}
    for label, total, inside in (("Figure", 5, 5), ("Table", 13, 4)):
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
                "python check.py",
                "python replay.py --case unchanged --out audit",
                "python compare.py --case third-run",
                "python reproduce.py --out rerun --jobs 3",
                "python entrant.py score --predictions p.csv --out mine",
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
