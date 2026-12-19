# SpaceWx-Bench: Evaluating Space Weather Forecasts from Measurements to Warnings

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed analysis checkout](https://github.com/zubin-zhou/SpaceWx-Bench/tree/705ece8326306d88e5c72734ab24a5ec484ed7ba) · [Offline starter](../kits/SpaceWx-Bench-Start.zip) · [Sources and usage terms](../SOURCES.md)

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

## Find the supporting evidence

Read the paper's nine appendix pages for the evidence behind the primary results. The [technical reference and code index](https://github.com/zubin-zhou/SpaceWx-Bench/tree/705ece8326306d88e5c72734ab24a5ec484ed7ba/docs/technical) links the extended checks to scripts and data. A [PDF](../docs/technical/SpaceWx-Bench-Technical-Reference.pdf) and [compilable source](../docs/technical/Technical-Reference-Source.zip) are included.

| Appendix | Question | Printed evidence |
| --- | --- | --- |
| A | What could be used at the deadline? | Development and replay calendars, file access and fallbacks |
| B | Which scores are comparable? | Panel losses, paired tests and the image-only diagnostic |
| C | Which cases and inputs explain the difference? | D2 coverage and direct contrast, D3 missing inputs and D6 lead-specific errors |
| D | Which storms change? | Intact services, calibration and alert rule sensitivity |
| E | Which comparisons survive shared file loss? | Recurrence, proof, exact counts and time resampling |
| F | How can I check a result or score my model? | Offline commands, two scoring routes and provider rebuild receipts |

From the repository root run **python docs/technical/verify.py** to check the aggregate values for Tables 12–17. This uses the Python standard library. For D1–D3, distinguish these receipts from a new measurement download.
