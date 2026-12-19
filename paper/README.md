# SpaceWx-Bench: A Space Weather Benchmark Linking Forecasts to Input Versions and Warning Events

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed experiment tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/0110195a4556a3e5cd72bff02b1558ecf609287b) · [Task registry](../docs/TASKS.md) · [Terms](../SOURCES.md)

The paper links seven development tasks to three reliability evaluations. The eight main pages contain four figures and four tables. Page 9 lists the references. Appendices A–J occupy pages 10–19. The [data card](../docs/DATA_CARD.md) describes the version, license and access rules for each source.

## Locate the evidence

| Item | Reproduction inputs |
|---|---|
| Introduction | [Same primary and terminal forecasts](../experiments/certify/options/README.md), [file lists and scores](../experiments/certify/options/tables/kp/backup_pairs.csv) and [event timelines](../experiments/validation/results/timeline.csv) |
| Table 1 | [Capabilities and sources for the cited examples](../experiments/value/COMPARISON.md) |
| Figure 1 and Table 2 | [13 folds](../experiments/resource/registry.csv), [test decisions](../experiments/resource/schedule.csv) and [option counts](../experiments/resource/bridge.csv) |
| Figure 2 | [Flux reports](../experiments/radio/data/report.csv), [forecast fields](../experiments/radio/data/values.csv), [edition lookup](../experiments/value/results/coverage.csv) and [paired date draws](../experiments/value/results/blocks.csv) |
| Table 3 | [All panels](../experiments/resource/development.csv), [attention models](../experiments/resource/tests/deep.csv) and [how to rebuild the displayed cells](../experiments/value/README.md#reading-the-development-table) |
| Figure 3 | [Bulletin gain by model and history](../experiments/validation/results/radio_checks.csv), [target-day contrasts](../experiments/validation/results/flare.csv) and [paired checks](../experiments/validation/README.md) |
| Figure 4 | [Two peak events](../experiments/validation/results/timeline.csv), [ten severe episodes](../experiments/validation/results/events.csv) and [12 scoring protocols](../experiments/validation/results/protocols.csv) |
| Table 4 | [Date draws](../experiments/unified/time/out/blocks.csv) and [common histories](../experiments/unified/scope/README.md) |
| Appendices A–G | [Task definitions](../docs/DATASETS.md), [replay](../experiments/certify/README.md), [decisions](../experiments/unified/decision/README.md) and [extensions](../experiments/reliability/README.md) |
| Appendices H–J | [Surya](../experiments/resource/surya/README.md), [model controls](../experiments/resource/tests/README.md), [edition audit](../experiments/value/README.md) and [statistical checks](../experiments/validation/README.md) |

## Reproduce the paper

To add a predictor, see the [model adapter](../experiments/value/README.md#use-your-own-model). The evaluator reuses the calendar and event definitions.

Use the [offline kit](../kits/SpaceWx-Bench-Compare.zip) or a checkout with Python 3.11 and NumPy 2.2.6. Choose new output directories.

~~~sh
python benchmark.py tables --out tables
python benchmark.py audit --out review
python benchmark.py validate --out checks
~~~

Tables reads the released scores. Audit recomputes the edition control and short-history radio comparison. Validate replays the Kp cases and checks the paired contrasts and metadata. For model fitting and the full search, see [the workflow](../experiments/value/README.md). D1–D3 require provider data for retraining.

The Overleaf project includes the four vector figures, the drawing program and a pinned experiment commit. Use main.tex with pdfLaTeX and BibTeX. The [layout report](layout.json) separates typesetting checks from author confirmation.
