# SpaceWx-Bench: When Are Forecast Rankings Reliable Under Shared Input Outages?

[Task registry](../docs/TASKS.md) · [Scores, outages and physical references](../experiments/unified/scope/README.md)

[English manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Model entry](../experiments/unified/README.md) · [Fixed analysis tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/6a93807af3fc8c96dc1e8d57e9c24a497fd2a984) · [Data providers](../SOURCES.md)

The paper uses KP, D5 and D6 for the three outage tasks. T2 in the numbered study uses matched training rows. Use D5 and the fixed analysis tree to reproduce the paper tables.

## Three questions

1. Which rankings can a shared file history resolve? KP gains 15 strict hit leads. D5 has only 22 positive days and no strict lead. Within-lead pairing already recovers the five strict D6 comparisons.
2. Which of these leads survive changes in verification and outage rules? Follow a fixed pair and direction. A zero endpoint permits a tie. Both signs permit either service to win.
3. Can the comparison improve later choices? The eleven-service tests show no list advantage over intact ranking at equal size. A list gets credit for its best member after seeing the outage. A fixed service does not have that freedom.

## Locate the evidence

| Paper | Data and computation |
|---|---|
| Figure 1 and Table 1 | [Calendars and calls](../experiments/unified/matrix/out/intact.csv) and [routing](../experiments/certify/tasks.py). The diagram is schematic. |
| Figure 2 | [Intervals](../experiments/unified/stability/out/grid.csv). Reverse Hinge minus MLP in 2025 with group 3, two runs, costs 0 and 48. |
| Figure 3 | [Reference pairs](../experiments/unified/stability/out/edges.csv) with extra = 1, [directions](../experiments/unified/stability/out/tracking.csv) at cost 0 and [omissions](../experiments/unified/stability/out/omit.csv). |
| Figure 4 | [Archive layouts](../experiments/unified/stability/out/layouts.csv) and [annual choices](../experiments/unified/decision/out/rosters.csv) with pool 11 and block full. Panel B starts in February in each year. |
| Table 2 | [Windows](../experiments/unified/matrix/out/summary.csv) with KP joint5, D5 and D6 original, 5% and two runs. Use eleven KP services here. The offline core includes six. |
| Table 3 | [Efficiency](../experiments/unified/decision/out/efficiency.csv), [sampling](../experiments/unified/stability/out/samples.csv) and [isolated timing](../experiments/unified/decision/out/isolated.csv) |
| Tables 4 and 5 | [Brier errors](../experiments/reliability/tables/model1/brier.csv), [intact predictions](../experiments/unified/matrix/out/intact.csv) and [development splits](../experiments/development/manifest.csv) |
| Table 6 | [Protocol grid](../experiments/unified/stability/out/summary.csv). Counts of strict leads and counts retaining the original direction have different denominators. |
| Tables 7 and 8 | [Terminal policies](../experiments/unified/transfer/out/kp_summary.csv) and [radio flux controls](../experiments/certify/options/tables/d6/summary.csv) |
| Other checks | [Matched D5 fits](../experiments/unified/stability/out/d5_pairs.csv), [recovery](../experiments/unified/decision/out/backup.csv), [cyclone onsets](../experiments/unified/transfer/out/ep_coverage.csv) and [external tasks](../experiments/reliability/README.md) |

## Reproduce

Use the full analysis tree linked above with Python 3.11 and NumPy 2.2.6. Choose fresh output folders.

~~~sh
python benchmark.py all --out examples
python benchmark.py matrix --out core
python experiments/unified/stability/check_lists.py .
python experiments/unified/decision/clean.py . demo
~~~

The first two commands also work in the [comparison kit](../kits/SpaceWx-Bench-Compare.zip). The third replays 10,560 endpoints and 851 omission witnesses. The fourth tests the packaged core and an example entrant. For numerical rebuilds see [stability](../experiments/unified/stability/README.md) and [decision](../experiments/unified/decision/README.md).

From the extracted source root run `python analysis/draw.py EXPERIMENTS` with ReportLab 5.0.1. EXPERIMENTS is the experiments directory of the fixed tree. Figures are included. Typeset main.tex with pdfLaTeX and BibTeX. The optional PDF inspector uses PyMuPDF 1.26.5. Exit 2 flags the omitted contact address for author confirmation. This is a research draft.
