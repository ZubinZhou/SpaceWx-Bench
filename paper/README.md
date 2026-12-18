# SpaceWx-Bench: A Time-Aligned, Version-Aware Benchmark for Space Weather Forecasting

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed experiment tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/4ea0786a1a3eff3b3921d67f5d080b81d52ddf1b) · [Task registry](../docs/TASKS.md) · [Terms](../SOURCES.md)

The eight-page paper separates model development on seven schedules from three evaluations of services on linked versions. The references start on page 9 and Appendices A–I cover pages 10–18.

**Calendar clarification.** Table 2 of the preview gives September 2026 as the latest test month. D1 has a 14 October issue with a 17 October target. See [all fold dates](../experiments/resource/registry.csv). The benchmark calendars and scores are unchanged. [Rebuild Table 3 and check the two patch models](../experiments/value/README.md#reading-the-development-table).

| Item | Reproduction inputs |
|---|---|
| Figure 1 and Tables 1–2 | Related resources in the bibliography, [folds](../experiments/resource/registry.csv), [test decisions](../experiments/resource/schedule.csv) and [option counts](../experiments/resource/bridge.csv) |
| Figure 2 | [Two reports for one target](../experiments/resource/example.py) and [forecast records](../experiments/radio/data/report.csv) |
| Table 3 | [Development panels](../experiments/resource/development.csv), [attention models](../experiments/resource/tests/deep.csv) and [matched histories](../experiments/resource/model/metrics.csv) |
| Figure 3 | [History comparisons](../experiments/resource/tests/summary.csv), [shared interruptions](../experiments/resource/tests/joint.csv) |
| Figure 4 | [Paired day intervals](../experiments/resource/tests/ci.csv), [Kp warning rules](../experiments/unified/stability/out/grid.csv) |
| Table 4 | [Date draws](../experiments/unified/time/out/blocks.csv) and [pairwise comparisons](../experiments/unified/scope/README.md) |
| Appendices A–G | [Task definitions](../docs/DATASETS.md), [replay](../experiments/certify/README.md), [decisions](../experiments/unified/decision/README.md), [extensions](../experiments/reliability/README.md) |
| Appendices H–I | [Surya readouts](../experiments/resource/surya/README.md) and [controls](../experiments/resource/tests/README.md) |

Run python experiments/resource/tests/report.py in the full checkout for aggregate checks. The Overleaf archive contains a drawing script and compiled figures. See analysis/README.md in that archive. The [layout check](layout.json) uses PyMuPDF. Author contacts require confirmation before submission.
