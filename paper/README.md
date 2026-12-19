# SpaceWx-Bench: A Version-Aware Benchmark for Space Weather Forecasting and Evaluation

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed experiment tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/2ef6385e15325d8a9d5cda5ab8ccbbd6d4d928ec) · [Task registry](../docs/TASKS.md) · [Terms](../SOURCES.md)

The paper links seven development tasks to three reliability evaluations. The eight main pages contain four figures and three tables. Page 9 lists the references. Appendices A–L occupy pages 10–22. The [data card](../docs/DATA_CARD.md) describes the version, license and access rules for each source.

## Locate the evidence

| Item | Reproduction inputs |
|---|---|
| Introduction | [2024 common-slot comparison](../experiments/atlas/archive/common.csv) and [calibration](../experiments/atlas/archive/calibration.csv) |
| Table 1 | [Capabilities and sources for the cited examples](../experiments/value/COMPARISON.md) |
| Figure 1 and Table 2 | [Schedule](../experiments/resource/registry.csv) and [options per decision](../experiments/resource/bridge.csv) |
| Figure 2 | [Common editions](../experiments/atlas/archive/common.csv), [row and linked results](../experiments/findings/links.csv) and [independent replay](../experiments/findings/replay_check.csv) |
| Table 3 | [Input groups and scores](../experiments/findings/matrix.csv), [all model panels](../experiments/findings/scores.csv) and [assembly](../experiments/value/tables.py) |
| Figure 3 | [Paired contrasts](../experiments/findings/contrasts.csv) and [flux windows](../experiments/findings/solar_hac.csv) |
| Figure 4 | [Extrema](../experiments/unified/matrix/out/pairs.csv), [time samples](../experiments/unified/time/out/summary.csv), [allocations](../experiments/findings/matched.csv) and [costs](../experiments/findings/costs.csv) |
| Appendix L | [Models, code and sensitivity analyses](../experiments/findings/README.md) |
| Appendices A–G | [Task definitions](../docs/DATASETS.md), [replay](../experiments/certify/README.md), [decisions](../experiments/unified/decision/README.md) and [extensions](../experiments/reliability/README.md) |
| Appendices H–J | [Surya](../experiments/resource/surya/README.md), [model controls](../experiments/resource/tests/README.md), [edition audit](../experiments/value/README.md) and [statistical checks](../experiments/validation/README.md) |
| Appendix K | [Archive replays](../experiments/atlas/archive/README.md), [extra baselines and replication](../experiments/atlas/models/README.md) and [flux estimates](../experiments/atlas/models/flux.csv) |

## Read Table 3

Hist. is ridge regression using the same available target history as TimesFM. DLinear and PatchTST also use the target series on D1–D3. Task-specific fits can see more variables. The D6 27- and 81-day linear fits add observations. In panel B compare probabilities within the same update, clock and label product. The seven Hist. entries come from model/metrics.csv. The extended matrix also includes Chronos-Bolt Tiny and Chronos-2. The training regimes differ.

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

The tables command rebuilds Table 3 and its 102 source values. Audit recomputes the edition control and short-history radio comparison. Validate replays the Kp cases and checks the paired contrasts and metadata. For model fitting and the full search, see [the workflow](../experiments/value/README.md). D1–D3 require provider data for retraining.

The Overleaf project includes the four vector figures, the drawing program and a pinned experiment commit. Use main.tex with pdfLaTeX and BibTeX. The [layout report](layout.json) separates typesetting checks from author confirmation.
