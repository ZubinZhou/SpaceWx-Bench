# SpaceWx-Bench: Testing Forecast Rankings under Shared Input Outages

[English manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Model entry](../experiments/unified/README.md) · [Fixed analysis tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/ec8a9c8b933472026e6393040b37463933af4ea0) · [Data providers](../SOURCES.md)

## Locate the evidence

| Paper | Data and computation |
|---|---|
| Figure 1 and Table 1 | [Calls](../experiments/unified/matrix/out/intact.csv), [routing](../experiments/certify/tasks.py) |
| Figure 2 and Table 2 | [Intervals](../experiments/unified/matrix/out/pairs.csv), [windows](../experiments/unified/matrix/out/summary.csv). Use KP joint5 and D5/D6 original, 5% and two runs. Figure 2 reverses the stored Hinge minus MLP orientation. |
| Figure 3 | [Run limits](../experiments/unified/matrix/out/matrix.csv). KP uses eleven services. |
| Table 3 | [Search and sampling](../experiments/unified/matrix/out/benchmark.csv). Six KP services with per-lead calibration. |
| Table 4 | [Brier scores](../experiments/reliability/tables/model1/brier.csv) and intact KP joint5 alerts |
| Table 5 | [Terminal policies](../experiments/unified/transfer/out/kp_summary.csv), rotations −1 and 0 |
| Figure 4 | [Matched policies](../experiments/unified/transfer/out/hist_services.csv), joint rule on three 2026 panels |
| Transfer | [Per-lead selection](../experiments/reliability/tables/audit1/transfer.csv), [additive tasks](../experiments/reliability/tables/cross3/pairs.csv), [cyclone onsets](../experiments/unified/transfer/out/ep_coverage.csv) |
| Appendices | [Study reproduction](../experiments/unified/README.md), [model fitting](../experiments/reliability/README.md), [controls](../experiments/certify/README.md) |

From the extracted source root run `python analysis/draw.py EXPERIMENTS` with ReportLab 5.0.1. EXPERIMENTS is the experiments directory of the fixed tree. Figures are included. Typeset main.tex with pdfLaTeX and BibTeX. The optional PDF inspector uses PyMuPDF 1.26.5. Exit 2 flags the omitted contact address for author confirmation. This is a research draft.
