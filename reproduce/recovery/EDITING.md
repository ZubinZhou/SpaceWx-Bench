# SpaceWx-Bench · Manuscript source

This source produces **SpaceWx-Bench: What Does a Forecast Update Add?** All 34 TeX, class, figure and supporting files match the verified [research source](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ad6a11d11d82143c37cd1b36065602924f8da9a3/companions/increment/joint/paper) byte for byte. Only this README differs. The [paper and numerical bundle](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ad6a11d11d82143c37cd1b36065602924f8da9a3/companions/increment/joint/paper) retain their original checksums and the earlier README. The model walkthrough belongs in the numerical bundle.

## Compile before editing

Upload this source ZIP to an empty Overleaf project. Select `main.tex` in the root and pdfLaTeX with TeX Live 2026. The project uses the installed `acmart` class. Keep the template reference material inside `acm-template`. The bibliography is in the manuscript. There is no external data request, shell escape or separate bibliography run.

For a local build, run `pdflatex -no-shell-escape -halt-on-error main.tex` three times. The reference draft has 24 pages, with references beginning on page 8. Engine, fonts, dates and metadata can change PDF bytes. Compare manuscript members before diagnosing a rendering difference.

## Prepare the author version

Edit a copy of `authors.tex` only after the authors have approved their names, order, affiliations and contact details. Confirm funding, acknowledgments, the disclosure of AI use and the public artifact links. Review all values and scientific claims. Recompile the changed project and check page breaks, figures, tables, hyperlinks and references. The published preview still uses a placeholder.

The [official KDD 2027 instructions](https://kdd2027.kdd.org/datasets-and-benchmarks-track-call-for-papers/) require author information for single-blind review. For the submitted PDF, fit the main content in eight pages, followed by references and any appendix. If accepted, the proceedings version has a separate limit of 12 pages, including at most nine content pages and three pages for references and appendix combined.

## Check the results

The following commands run in the extracted **Article ZIP**, separate from this source project.

1. Download [SpaceWx-Bench-Article.zip](https://github.com/ZubinZhou/SpaceWx-Bench/raw/ad6a11d11d82143c37cd1b36065602924f8da9a3/companions/increment/joint/paper/SpaceWx-Bench-Article.zip). Its SHA-256 is `dbdbd61bb078fd168b47ad3ad26e0dde4341a5b68cf2a724460cb33b7cea6329`. Extract the outer archive once. Leave the inner ZIPs closed.
2. With CPython 3.11, run `python -IBS check.py out` there. Inspect `out/complete.json`. This path uses the standard library.
3. To regenerate scores, install the pinned wheels in a fresh environment as in the [replay guide](https://github.com/ZubinZhou/SpaceWx-Bench/tree/4114525432a33cfea2a4f506e0cc511089d584c8/reproduce/final/README.md). Run `python -IB check.py run --mode replay`. Compare `run/portable.json` to `portable-lock.json`. For a model submission use the [separate walkthrough](https://github.com/ZubinZhou/SpaceWx-Bench/tree/4114525432a33cfea2a4f506e0cc511089d584c8/reproduce/final/GUIDE.md).
4. In that same directory, `python -IBS tables.py run/study regenerated` creates the four report tables. The [replay guide](https://github.com/ZubinZhou/SpaceWx-Bench/tree/4114525432a33cfea2a4f506e0cc511089d584c8/reproduce/final/README.md) also describes how to reproduce the figure. Earlier paired tables and figures retain their [original procedures](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ed2595ef466cc03c2fab6e33ce18bce2069d6163/reproduce/radio_entry).

The [delivery study](https://github.com/ZubinZhou/SpaceWx-Bench/tree/288d7164b642696e81f1aefebb76a153a558f23f/experiments/joint) and [numerical records](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ad6a11d11d82143c37cd1b36065602924f8da9a3/companions/increment/joint/results) describe retrospective experiments. Original products have separate terms and edition requirements. The offline scores do not establish that a user received a report on time.
