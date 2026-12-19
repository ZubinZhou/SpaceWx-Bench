# SpaceWx-Bench: A Space Weather Benchmark for Separating Model and Data Effects

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed experiment tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/8f1c48ed7e6309f5d7bab8690328fe5b29a3c28c) · [Task registry](../docs/TASKS.md) · [Terms](../SOURCES.md)

The eight main pages contain four figures and four tables. References start on page 9. Appendices A–N cover pages 10–22. [Try a new model](../START-HERE.md) · [Data and access](../docs/DATA_CARD.md)

## Locate the evidence

| Paper | Reproduce or inspect |
|---|---|
| Figure 1 and Appendix N | [Coverage and measurement checks](../experiments/comparisons/external/README.md), [annual Dst gaps](../experiments/comparisons/external/dst.csv), [substitution](../experiments/comparisons/external/substitute.csv) and [repeated selection](../experiments/comparisons/external/latency.csv) |
| Figure 2 | [Complete inputs versus all verified calls](../experiments/comparisons/modern.csv), [weighting](../experiments/comparisons/pooling.csv) and [other transfers](../experiments/comparisons/transfer.csv) |
| Introduction and Section 7 | [NOAA and IEM by year](../experiments/atlas/archive/common.csv), [archive design](../experiments/atlas/archive/README.md) and [offline evidence guide](../Evidence.html) |
| Table 1 | [Direct external controls](../experiments/comparisons/external/README.md), [related resources](../experiments/value/COMPARISON.md) and [operational flare rule](../experiments/comparisons/zero_rule.csv) |
| Table 2 | [Schedule](../experiments/resource/registry.csv) and [options per call](../experiments/resource/bridge.csv) |
| Table 3 | [102 scores](../experiments/findings/matrix.csv) and [baseline definitions](../experiments/findings/code/README.md) |
| Table 4 and Figure 3 | [Coverage and input changes](../experiments/comparisons/matrix.csv), [history contrasts](../experiments/comparisons/windows.csv) and [annual results](../experiments/comparisons/time.csv) |
| Figure 4 | [Matched Kp deadlines](../experiments/comparisons/kp.csv), [service comparison](../experiments/comparisons/translation.csv) and [fallback policy](../experiments/comparisons/backup.csv) |
| Sections 7 and 8 | [Storm alerts and costs](../experiments/findings/README.md), [radio flux histories](../experiments/comparisons/history_gain.csv), [starter](../START-HERE.md) |
| Appendices | [Model and service checks](../experiments/README.md), [Surya](../experiments/resource/surya/README.md) and [new comparisons](../experiments/comparisons/README.md) |

## From a full checkout

~~~sh
python evidence.py
python experiments/comparisons/check.py
python start.py --out first
python benchmark.py tables --out tables
python benchmark.py audit --out review
python benchmark.py validate --out checks
~~~

The tables command rebuilds Table 3 and its 102 source values. Audit recomputes the edition control and short-history radio comparison. Validate replays the Kp cases and checks the paired contrasts and metadata. For model fitting and the full search, see [the workflow](../experiments/value/README.md). D1–D3 require provider data for retraining.

The Overleaf project includes the four vector figures, the drawing program and a pinned experiment commit. Use main.tex with pdfLaTeX and BibTeX. The [layout report](layout.json) separates typesetting checks from author confirmation.
