# SpaceWx-Bench · When Do Forecast Updates Help?

[Review draft](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf project](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Numerical reproduction](../REPRODUCE.md) · [Credits](CREDIT.txt)

The main paper spans pages 1–8, references 9–10 and supporting material 11–45. Author details are pending. The source includes the bibliography, vector figures, redraw programs and template materials. Open the extracted README for compilation and illustration checks. The authors and affiliations must be confirmed separately.

[Evaluate a forecast](../START.md) · [Checks for Appendix O](../experiments/checks/README.md)

| Question | Evidence |
|---|---|
| Can the model ranking reverse? | Figure 1, Tables 5 and 46–48, [common lists, interval comparisons and quiet warnings](../experiments/pairs/README.md) |
| Could a missing report change more than one forecast? | Figure 9, Tables 2–3, [method and proofs](../experiments/linked/METHOD.md), [integer budgets](../experiments/linked/results/frontier.csv) |
| Would a different minimum gain change the decision? | [Save Outages.html](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Outages.html), then [check an exported set](../experiments/thresholds/README.md) |
| Is an extra day of magnetic observations doing the work? | Figure 3 and [paired contrasts](../experiments/linked/results/pooled_bands.csv) |
| Does an update improve early warning? | Table 4 and [equal false alarm comparisons](../experiments/onsets/README.md) |
| What survives greedy search, later delivery or a constant position cue? | Tables 43–45 and [replay scripts](../experiments/checks/README.md) |
| Can the figures and results be reconstructed? | Appendix N, [study guide](../experiments/linked/README.md) and [platform receipts](platforms.json) |

For the optional PDF check use CPython with PyMuPDF 1.26.5. In this directory run `python -IB check_review_pdf.py SpaceWx-Bench-KDD-2027-preview.pdf`. The [published layout report](layout.json) records the page and link checks. Exit 2 denotes a pending author block, 1 a possible layout or content issue, 0 a pass on automated checks. This check cannot confirm authorship or readiness to submit.

Delivery and access are simulated. All examples concern historical archives. The receiver's actual timing is unknown. Consult the [source restrictions](../SOURCES.md) before redistributing records.
