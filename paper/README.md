# SpaceWx-Bench: Evaluating Space Weather Forecasts with Time-Aligned Observations and Versioned Bulletins

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed experiment tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/3263616b41a16b257cf9a04f8ad88539cc6e3f4c) · [Task registry](../docs/TASKS.md) · [Terms](../SOURCES.md)

The paper separates comparisons with matched histories from comparisons of complete services. Section 7 traces two calls for a single radio flux target, explains how to replay a submitted service and identifies two tests of transfer to other years and real delivery conditions.

## Locate the evidence

| Paper item | Inputs |
|---|---|
| Figure 1 and Tables 1–2 | [13 folds](../experiments/resource/registry.csv), [test calls](../experiments/resource/schedule.csv), [version counts](../experiments/resource/bridge.csv), [coverage](../experiments/unified/scope/out/coverage.csv) |
| Tables 3–4 | [75 panels](../experiments/resource/development.csv), [matched histories](../experiments/resource/model/metrics.csv), [reference sensitivity](../experiments/resource/alt/metrics.csv) |
| Figure 2 | [R3 comparisons](../experiments/resource/pairs), [D6 paired intervals](../experiments/resource/model/metrics.csv) |
| Figure 3 | [Daily Brier contributions](../experiments/resource/rare/brier.csv), [alerts](../experiments/resource/rare/alerts.csv) |
| Figure 4 | [Warning rules](../experiments/unified/stability/out/grid.csv) |
| Table 5 | [Paired date draws](../experiments/unified/time/out/blocks.csv), [expanded roster](../experiments/unified/scope/README.md) |
| Appendix H, Table 11 | [Image-only Surya](../experiments/resource/surya/README.md) on matched D1 and D2 test calls and D5 validation days. |
| Appendices | [Development splits](../docs/DATASETS.md), [service protocol](../experiments/certify/README.md), [decisions](../experiments/unified/decision/README.md), [extensions](../experiments/reliability/README.md) |

For the exact commands see [the research guide](../experiments/resource/README.md). The source archive includes the figure script. Run it from the extracted source folder with the fixed experiment checkout. [Layout audit](layout.json) uses PyMuPDF 1.26.5. Contact information remains subject to author confirmation.
