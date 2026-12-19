# SpaceWx-Bench: Evaluating Space Weather Forecasts from Measurements to Warnings

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed code and inputs](https://github.com/zubin-zhou/SpaceWx-Bench/tree/bd665ded067840e132a06c43406c8a391f41d5b9) · [Scoring guide](../analysis/README.md) · [Source terms](../SOURCES.md)

The main paper spans eight pages, with two figures and seven tables. References start on page 9. Appendices A–O follow on pages 10–25.

## Reproduce the primary comparisons

From the root of the [fixed checkout](https://github.com/zubin-zhou/SpaceWx-Bench/tree/bd665ded067840e132a06c43406c8a391f41d5b9) run the following commands. The first uses the standard library. Use Python 3.11 with NumPy 2.2.6 for the other two. Choose a fresh output directory outside the checkout.

~~~sh
python analysis/audit.py
python analysis/audit.py intervals
python analysis/audit.py warnings --out ../warnings
~~~

The [starter kit](../kits/SpaceWx-Bench-Start.zip) supports the first two checks and accepts new predictions for D4 through D7. For D1 through D3 obtain matching provider inputs using the [access guide](../docs/ACCESS.md). [Try a forecast or replay adapter](../analysis/README.md).

| Paper | Inputs and interpretation |
| --- | --- |
| Tables 1–2 | [Primary panels](../analysis/primary/results/panels.csv), [coverage](../analysis/primary/results/support.csv) and [absolute losses](../analysis/primary/results/primary.csv) |
| Table 3 | [Loss totals](../analysis/primary/results/blocks.csv) and [paired resampling](../analysis/primary/intervals.py). The D6 test concerns direct levels. [Flux changes](../analysis/primary/results/d6_change.csv) give a separate sensitivity check. |
| Figure 2 and Tables 4–5 | [Retained cases](../analysis/policy/results/d2_scores.csv), [input windows by year](../analysis/primary/results/d2_windows.csv), [input comparisons](../experiments/comparisons/matrix.csv) and [matching the preprocessing](../experiments/forecast-audit/README.md) |
| Figure 1 and Table 6 | [Policies](../analysis/policy/results/r1_scores.csv) and [event patterns](../analysis/policy/results/r1_event_sets.csv). Select available. Compare Combined with Always_cal at the same validation budget. |
| Table 7 and Table 9 | [Paired ranges](../analysis/primary/results/gap_margins.csv), [intact services](../analysis/primary/results/gap_services.csv) and [exact joint replay](../experiments/certify/README.md) |

## Check individual events

The warnings command regenerates the base replay under ../warnings/base and the calibrated policy comparison under ../warnings/paired. Use r1_event_sets.csv in the latter to verify 16 gains, 19 losses and five shared detections. Bulletin covers 15 of the gains. At 48 false hours per detection, the 2026 comparison improves by 111 hours. Relative to silence, Combined scores −36 and the separate Linear service scores +84.

For the additional fallback diagnostic, run **python paper/reconcile.py . ../warnings/base --csv ../events.csv** from this checkout. It compares Combined with Native, which changes route on missing bulletins. Expect 18 gains and eight losses. These are different policies from the main comparison.

Compile main.tex in the Overleaf source with pdfLaTeX and BibTeX. The source contains the aggregate evidence and figure generator. See the [layout report](layout.json) for this PDF.
