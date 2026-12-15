"""Offline checks for a PDF compiled from the archive transfer review source.

Run python -IB check_review_pdf.py main.pdf with PyMuPDF available.
This checks the compiled PDF only. It cannot certify identities, editorial consent,
license terms, semantic accuracy, conference eligibility or final typesetting.
No PDF content, author names or email addresses are logged or sent anywhere.
"""

import argparse
import json
import re
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pymupdf as pdf

TITLE = "SpaceWx-Bench: What Does a Forecast Update Add?"
REF = "81819f22968b1342a0c3ee381edcc9d1c16a9f73bc7227c012eb077984ad9181"
BASE = "https://github.com/ZubinZhou/SpaceWx-Bench/"
PINS = (
    "blob/main/reproduce/transfer/history/README.md",
    "tree/full-materials/companions/transfer/history/paper",
    "tree/201813e7206168364f378347103df1b48e67fda5/experiments/action",
    "tree/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer",
    "tree/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer",
    "blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/ADAPTER.md",
    "blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/bundle.py",
    "blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/PARTICIPANT.md",
)
HEADINGS = ("Conclusion", "Use of Generative AI", "Acknowledgments", "References")


def inspect(document, digest):
    """Use text, captions, page geometry and link annotations from the finished file."""
    if document.needs_pass or not document.is_pdf or not len(document):
        raise ValueError("Supply one unencrypted PDF")
    issues = []
    pages = [p.get_text() for p in document]
    found = {}
    for label in HEADINGS:
        hits = [
            page
            for page, text in enumerate(pages, 1)
            if label in (line.strip() for line in text.splitlines())
        ]
        found[label] = hits
        if len(hits) != 1 or hits[0] > 8:
            issues.append("Check heading and page limit for " + label)
    if not all(
        x in " ".join(" ".join(pages[:8]).split())
        for x in (
            "Codex",
            "981",
            "0.078",
            "0.020",
            "20 of 45",
            "1,004",
            "96.7",
            "1,041",
            "0.0000266",
            "0.592",
            "0.062",
            "0.228",
            "3,542",
            "118,272",
            "67,888",
            "python -IBS check.py out",
            "0.0055",
            "0.0337",
            "0.663",
            "2,738",
            "2,880",
            "0.0114",
            "2,943",
            "3,012",
            "0.219",
            "Explore.html",
            "0.963",
            "0.578",
            "0.565",
            "0.599",
            "0.053",
            "27,624",
            "4,022",
            "664",
            "6,072",
            "3,356",
            "4,574",
            "30 of 48",
            "2.45",
            "0.39",
            "DAYPRE",
            "3HRCON",
        )
    ):
        issues.append("Check disclosure and headline results within the first eight pages")
    if " ".join((document.metadata.get("title") or "").split()) != TITLE:
        issues.append("Check edition and PDF title")
    if not all(x in pages[0] for x in ("Abstract", "981", "200", "Belgian", "report", "lead")):
        issues.append("Check first page and abstract")
    if any("??" in text for text in pages):
        issues.append("Check unresolved TeX references")
    if any(not text.strip() for text in pages):
        issues.append("Check empty or unreadable pages")
    if any(abs(p.rect.width - 612) > 1 or abs(p.rect.height - 792) > 1 for p in document):
        issues.append("Check ACM review paper size against the source")
    toc = [title for level, title, page in document.get_toc() if level == 1]
    if [t[:1] for t in toc if re.match(r"[A-I] ", t)] != list("ABCDEFGHI"):
        issues.append("Check appendix bookmarks A to I")
    if Counter(int(x) for text in pages for x in re.findall(r"^\[(\d+)\]", text, re.M)) != Counter(
        range(1, 80)
    ):
        issues.append("Check bibliography and reference numbering")
    captions = {}
    for kind, count in (("Figure", 12), ("Table", 45)):
        numbers = [
            (int(x), i)
            for i, text in enumerate(pages, 1)
            for x in re.findall("^" + kind + r" (\d+):", text, re.M)
        ]
        captions[kind] = len(numbers)
        if Counter(x for x, i in numbers) != Counter(range(1, count + 1)):
            issues.append("Check all captions of type " + kind)
        if any(i > 8 for x, i in numbers if x <= (3 if kind == "Figure" else 8)):
            issues.append("Check main content float positions for " + kind)
    links = [link for page in document for link in page.get_links()]
    urls = {link.get("uri") for link in links}
    if not all(BASE + tail in urls for tail in PINS):
        issues.append("Check version record and reproduction hyperlinks")
    if any(
        link["kind"] == pdf.LINK_GOTO and not (0 <= link.get("page", -1) < len(pages))
        for link in links
    ):
        issues.append("Check internal link destinations")
    if any(
        r[0] < -0.1 or r[1] < -0.1 or r[2] > p.rect.width + 0.1 or r[3] > p.rect.height + 0.1
        for p in document
        for r in p.get_text("blocks")
    ):
        issues.append("Check content beyond the page area")
    fonts = {r[0] for p in document for r in p.get_fonts(full=True)}
    if not fonts or any(not x or not document.extract_font(x)[3] for x in fonts):
        issues.append("Check font embedding")
    if "python -IB check.py rerun --mode replay" not in "\n".join(pages):
        issues.append("Check the reproduction appendix and replay command")
    top = pages[0].partition("Abstract")[0]
    pending = (
        digest == REF
        or not top
        or "@" not in top
        or re.search(r"authors?\s+pending|placeholder|anonymous|@example\.(org|net|com)", top, re.I)
    )
    author = (
        "confirm visible names, contacts and removal of placeholders"
        if pending
        else "manual confirmation required"
    )
    return {
        "sha256": digest,
        "reference_preview": digest == REF,
        "pages": len(pages),
        "headings": found,
        "captions": captions,
        "font_objects": len(fonts),
        "link_count": len(links),
        "checks_to_review": issues,
        "author_check": author,
        "possible_placeholder": bool(pending),
        "result": "inspect_layout"
        if issues
        else "complete_byline"
        if pending
        else "mechanical_checks_passed",
        "requires_human_review": True,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manuscript", type=Path)
    args = ap.parse_args()
    data = args.manuscript.read_bytes()
    with pdf.open(stream=data, filetype="pdf") as document:
        record = inspect(document, sha256(data).hexdigest())
    print(json.dumps(record, indent=2))
    return {"inspect_layout": 1, "complete_byline": 2, "mechanical_checks_passed": 0}[
        record["result"]
    ]


if __name__ == "__main__":
    sys.exit(main())
