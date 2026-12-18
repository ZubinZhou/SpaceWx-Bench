# SpaceWx-Bench: Auditing Forecast Rankings under Shared Bulletin Outages

[Manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf project](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Task registry](../docs/TASKS.md) · [Enter a model](../experiments/unified/README.md#bring-a-forecast) · [Fixed analysis tree](https://github.com/zubin-zhou/SpaceWx-Bench/tree/9ab958d0a20dbd1663540c2a74b1fe3a0382ccb9) · [Source terms](../SOURCES.md)

The paper asks which service wins across all allowed lists of missing bulletins, which comparisons survive a change in score or time sample, and whether a shortlist helps a later decision. The main study uses eleven T1 services, four T2 services with entrant-matched training data, and four T3 rules. The small demonstration has six T1 services. The wider D5 development fit is a separate control.

## Locate the evidence

| Item | Data and interpretation |
|---|---|
| Figure 1 and Table 1 | [Version calendars](../experiments/unified/scope/out/calendar.csv), [coverage](../experiments/unified/scope/out/coverage.csv), [task inputs](../docs/TASKS.md). The four-file example is schematic. |
| Figure 2 | [Event grid](../experiments/unified/stability/out/grid.csv). Select 2025, a three-hour quiet gap and cost zero. Negate and exchange the Hinge minus MLP endpoints. |
| Figure 3 | [Strict counts](../experiments/unified/scope/out/tracking.csv) and [same-pair changes](../experiments/unified/scope/out/contrasts.csv). Keep the 5% cap and the original pools. |
| Table 2 | [Separate and shared intervals](../experiments/unified/scope/out/pairs.csv), [time summary](../experiments/unified/time/out/summary.csv). Use the all rows. One service pair counts once per window for a given score. |
| Figure 4 | [Paired block frequencies](../experiments/unified/time/out/blocks.csv). Use 27 days and exclude ambiguous original orders. [Deletion results](../experiments/unified/time/out/delete.csv) omit one calendar block at a time. |
| Table 3 | [Locked annual selections](../experiments/unified/decision/out/rosters.csv), [fixed actions](../experiments/unified/time/out/actions.csv), [vote contrasts](../experiments/unified/time/out/paired.csv) and [source weights](../experiments/unified/time/out/source.csv). Use pool 11 and the full block. The 2026 selection test starts in February. |
| Physical references and placements | [References](../experiments/unified/scope/out/references.csv), [delay and loss checks](../experiments/unified/scope/out/placement.csv) and [reference definitions](../experiments/unified/scope/README.md). |
| Appendices | [Forecast development](../experiments/development/manifest.csv), [training and external comparisons](../experiments/reliability/README.md), [algorithm checks](../experiments/unified/decision/README.md) and [calibration and fallback](../experiments/unified/transfer/P1.md). |

## Reproduce

Use Python 3.11 with NumPy 2.2.6. From the full repository root choose fresh directories. The first command also runs in the [comparison kit](../kits/SpaceWx-Bench-Compare.zip).

~~~sh
python benchmark.py core --out core
python experiments/unified/stability/check_lists.py .
python experiments/unified/decision/clean.py . demo
~~~

The core comparison checks 48 pairs. The second command replays 10,560 endpoints and 851 group omissions. The third tests the packaged interface with an example service.

From an x64 MSVC tools shell, rebuild the expanded cross-score and time studies from archived forecasts. Each command checks its output against the included tables.

~~~sh
python benchmark.py study --out study
python experiments/unified/time/run_all.py time-out
~~~

The [protocol grid](../experiments/unified/stability/README.md) and [earlier annual decisions](../experiments/unified/decision/README.md) have separate rebuilds. Model fitting can require matching provider files. The time draws keep file identities fixed. Their frequencies have no operational outage-probability interpretation.

## Typeset the paper

From the extracted Overleaf source, run pdfLaTeX, BibTeX, then pdfLaTeX twice on main. The vector figures are included. To redraw them use ReportLab 5.0.1 with `python analysis/draw.py EXPERIMENTS`, substituting the fixed checkout's experiments directory. The optional [PDF checker](check_review_pdf.py) uses PyMuPDF 1.26.5. Exit 2 flags contact details for author confirmation. This is a research draft.
