# SpaceWx-Bench: A Version-Linked Benchmark for Space Weather Forecasting and Warning Reliability

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed experiment tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/a6846c7855b6b54ca9c455c133c13b8210fdc198) · [Task registry](../docs/TASKS.md) · [Terms](../SOURCES.md)

The paper links seven development tasks to three reliability evaluations. The eight main pages contain four figures and four tables. Page 9 lists the references. Appendices A–K occupy pages 10–20. The [data card](../docs/DATA_CARD.md) describes the version, license and access rules for each source.

## Locate the evidence

| Item | Reproduction inputs |
|---|---|
| Introduction | [2024 common-slot comparison](../experiments/atlas/archive/common.csv) and [calibration](../experiments/atlas/archive/calibration.csv) |
| Table 1 | [Capabilities and sources for the cited examples](../experiments/value/COMPARISON.md) |
| Figure 1 and Table 2 | [13 folds](../experiments/resource/registry.csv), [test decisions](../experiments/resource/schedule.csv) and [option counts](../experiments/resource/bridge.csv) |
| Figure 2 | [Target and onset](../experiments/validation/results/timeline.csv) and [MLP versus Hinge endpoints](../experiments/atlas/archive/roster.csv) |
| Table 3 | [Development](../experiments/resource/development.csv), [Channel](../experiments/resource/tests/deep.csv), [Matched target history](../experiments/resource/model/metrics.csv), [LightGBM and GRU](../experiments/atlas/models/scores.csv) and [table builder](../experiments/value/tables.py) |
| Figure 3 | [Matched archives](../experiments/atlas/archive/common.csv), [Brier contrasts](../experiments/atlas/models/flare.csv) and [coverage](../experiments/atlas/models/coverage.csv) |
| Figure 4 | [Stress and shifted gaps](../experiments/atlas/archive/summary.csv) and [date stability](../experiments/unified/time/out/summary.csv) |
| Table 4 | [Date draws](../experiments/unified/time/out/blocks.csv) and [common histories](../experiments/unified/scope/README.md) |
| Appendices A–G | [Task definitions](../docs/DATASETS.md), [replay](../experiments/certify/README.md), [decisions](../experiments/unified/decision/README.md) and [extensions](../experiments/reliability/README.md) |
| Appendices H–J | [Surya](../experiments/resource/surya/README.md), [model controls](../experiments/resource/tests/README.md), [edition audit](../experiments/value/README.md) and [statistical checks](../experiments/validation/README.md) |
| Appendix K | [Archive replays](../experiments/atlas/archive/README.md), [extra baselines and replication](../experiments/atlas/models/README.md) and [flux estimates](../experiments/atlas/models/flux.csv) |

## Read Table 3

The six middle columns use the task predictors. The last group puts supervised history ridge (Hist.) beside frozen Chronos-Bolt Tiny and Chronos-2. These three models use the same target history. The seven Hist. cells come from model/metrics.csv with subset all and model matched. The training regimes still differ. Compare rows within the same task, calendar, metric and information set.

## Reproduce the paper

[Run a new predictor](../START-HERE.md) · [Trace an endpoint](../walkthrough.ipynb) · [Versions and terms](../docs/RELEASE.md)

To add a predictor, see the [model adapter](../experiments/value/README.md#use-your-own-model). The evaluator reuses the calendar and event definitions.

Use the [offline kit](../kits/SpaceWx-Bench-Start.zip) or a checkout with Python 3.11 and NumPy 2.2.6. Choose new output directories.

~~~sh
python start.py --out first
python benchmark.py tables --out tables
python benchmark.py audit --out review
python benchmark.py validate --out checks
~~~

The tables command rebuilds Table 3 and its 105 source values. Audit recomputes the edition control and short-history radio comparison. Validate replays the Kp cases and checks the paired contrasts and metadata. For model fitting and the full search, see [the workflow](../experiments/value/README.md). D1–D3 require provider data for retraining.

The Overleaf project includes the four vector figures, the drawing program and a pinned experiment commit. Use main.tex with pdfLaTeX and BibTeX. The [layout report](layout.json) separates typesetting checks from author confirmation.
