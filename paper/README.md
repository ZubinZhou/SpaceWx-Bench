# SpaceWx-Bench: Evaluating Space Weather Forecasts from Measurements to Warnings

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed analysis checkout](https://github.com/zubin-zhou/SpaceWx-Bench/tree/68f18248d409d220af68e381669f4410e5d1dc79) · [Offline starter](../kits/SpaceWx-Bench-Start.zip) · [Sources and usage terms](../SOURCES.md)

## Reproduce the main results

Start at the root of the checkout, starter or extracted paper source. Install Python 3.11 and NumPy 2.2.6. These three commands work offline with the bundled evidence.

~~~sh
python analysis/audit.py
python analysis/audit.py intervals
python analysis/audit.py matched
~~~

| Result | Evidence and expected output |
| --- | --- |
| Tables 1–3 | [Task registry, scores and paired tests](../analysis/README.md). Check 23,489 verified primary calls, 87 scores and seven paired tests. |
| Figure 3 and Tables 4–5 | [Selection](../analysis/policy/results/d2_scores.csv) and [input comparisons](../experiments/comparisons/README.md). Rescore the same predictions after imposing coverage requirements. |
| Figure 4 | [Matched tests](../analysis/matched/README.md). The older tree minus newer ridge gives +0.378 nT. The flux comparison uses 1,004 dates. |
| Figures 1 and 5, Table 6 | [Three-service intersection](../analysis/matched/results/r1_threeway.csv) and [notice times](../analysis/matched/results/r1_timing.csv). Combined gains 16 detections and loses 19 against Always Native. It gains one and loses two against Bulletin. |
| Table 7 | [Exact file sets](../analysis/matched/results/r1_census.csv) and [paired dates](../analysis/matched/results/r1_utility.csv). Select credit 48. The two columns answer different questions. |

## Rebuild warnings from the forecast options

In the full checkout choose a fresh output path. Keep the same path in both commands.

~~~sh
python analysis/audit.py warnings --out ../warnings
python analysis/matched/replay.py ../warnings
~~~

These reconstruct the two reference comparisons and count the missing file sets for both periods. Use the [guide](../analysis/matched/README.md) to audit the D1–D3 rebuild, prepare the D6 adaptation or regenerate the figures. Follow the [scoring example](../analysis/README.md) for a new prediction file. Compile main.tex with pdfLaTeX and BibTeX. The [layout report](layout.json) covers this PDF.
