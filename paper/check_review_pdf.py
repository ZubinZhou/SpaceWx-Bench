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

REF = "9352b677ed55900b4df04101f9ee7deb7055e9b21ee9acc5bb53aa34edf5181a"
TITLE = "SpaceWx-Bench: Which Forecast Comparisons Survive Shared Bulletin Outages?"
KEYS = (
    "https://github.com/zubin-zhou/SpaceWx-Bench",
    "/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/certify",
    "/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/certify/tables",
    "/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/certify/shared",
    "/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/certify/replay",
    "/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/certify/rosters",
    "/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/certify/options",
    "/blob/2d14c233ab4972dec92380f1515b9b144d4c6cbb/kits/SpaceWx-Bench-Compare.zip",
    "/blob/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/choice/CREDIT.md",
    "/blob/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/pairs/DESIGN.md",
    "/blob/2d14c233ab4972dec92380f1515b9b144d4c6cbb/SOURCES.md",
    "/blob/2d14c233ab4972dec92380f1515b9b144d4c6cbb/docs/DATASETS.md",
    "/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/controls",
    "/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/fair/tables/decision",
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
    if not headings["References"]:
        raise ValueError("missing references")
    body = " ".join(" ".join(pages[:headings["References"][0]-1]).split())
    body = re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", body)
    for text in (
        "Abstract", "Actual delivery remains unknown.", "D5", "D6", "Brier", "Linear", "Base", "Hinge",
        "Residual", "Tree", "MLP", "Kp", "Codex", "maximum regret", "strict superiority",
        "0.0539", "0.0366", "129", "12.70%", "5%", "Greedy",
    ):
        need(text in body, "main content " + text)
    need("BMRS" not in body and "Reviewer pilots" not in body, "unrelated material")
    numbers_main = (
        "94,797,086", "45,189,129", "1,101", "1,227", "1,242", "837", "723", "2,943",
        "930", "900", "926", "720", "17", "19", "10/16", "0.312", "91.5",
    )
    for number in numbers_main:
        pattern = r"(?<![0-9])" + re.escape(number) + r"(?![0-9])"
        need(re.search(pattern, body.replace("-", "−")), "missing result " + number)
    need(all(n in pages[10] for n in ("0.22596", "0.25008", "0.00017")), "D6 precision in appendix")
    need("https://github.com/zubin-zhou/SpaceWx-Bench" in pages[0] and any(
        k.get("uri") == KEYS[0] for k in document[0].get_links()), "visible repository on page 1")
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
    for label, total, inside in (("Figure", 4, 4), ("Table", 9, 8)):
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
                "python experiments/certify/checks.py",
                "python experiments/certify/reproduce.py rebuilt",
            )
        ),
        "replay commands",
    )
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
