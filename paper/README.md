# SpaceWx-Bench: Auditing Model Comparisons from Forecast Schedules to Storm Warnings

[Paper](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Fixed experiments](https://github.com/zubin-zhou/SpaceWx-Bench/tree/e9319282a0339f86adf24443e679b204014e115c) · [Reproduction guide](../experiments/forecast-audit/README.md) · [Provider terms](../SOURCES.md)

The eight main pages contain four figures and four tables. References start on page 9. Appendices A–O cover pages 10–25.

## Follow the evidence

| Paper | Data and code |
|---|---|
| Figure 1, Tables 1 and 2 | [Task calendars](../experiments/resource/registry.csv), [development to replay keys](../experiments/resource/bridge.csv), [version checks](../experiments/comparisons/README.md) |
| Figure 2, Section 5.1 | [Nested samples](../experiments/forecast-audit/controls/selection_d2_groups.csv), [paired intervals](../experiments/forecast-audit/controls/selection_d2_ci.csv), [external values](../experiments/comparisons/external/substitute.csv) |
| Figure 3, Table 3 | [Fixed reference predictions](../experiments/comparisons/modern.csv), [matched preprocessing](../experiments/forecast-audit/controls/selection_d3_scores.csv), [training](../experiments/forecast-audit/matched.py) |
| Figure 4 and Section 6 | [Recency and history length](../experiments/comparisons/windows.csv), [matched D7 information](../experiments/comparisons/kp.csv), [flux histories](../experiments/comparisons/history_gain.csv) |
| Table 4 and Section 7 | [Three alert services](../experiments/forecast-audit/controls/selection_r1_scores.csv), [paired differences](../experiments/forecast-audit/controls/selection_r1_changes.csv), [replay code](../experiments/forecast-audit/warning.py) |
| Tables 7 and 8 | [Stability across samples and protocols](../experiments/unified/README.md), [shared file losses](../experiments/certify/README.md) |
| Tables 13 and 14 | [102 scores](../experiments/findings/matrix.csv), [inputs and samples](../experiments/comparisons/matrix.csv) |
| Appendix O | [Historical and diagnostic controls](../experiments/forecast-audit/controls/index.json), [scope of the checks](../experiments/forecast-audit/README.md) |

## From a full checkout

~~~sh
python experiments/forecast-audit/run.py
python experiments/forecast-audit/run.py R1 --out ../warnings
~~~

The first command checks the published tables. The second rebuilds Table 4 and its paired intervals from the repository. For Figure 2 and Table 3, see the [calendar preparation and refit commands](../experiments/forecast-audit/README.md). The starter's file tables/table3.csv contains the 102 baseline scores now displayed in Table 13.

[Try a new model](../START-HERE.md) · [Data and access](../docs/DATA_CARD.md) · [Numerical checks](../REPRODUCE.md)

## Check individual events

After the R1 command above, run the following from the same checkout with Python 3.11 and NumPy 2.2.6. Choose a new CSV filename.

~~~sh
python paper/reconcile.py . ../warnings --csv ../events.csv
~~~

[The script](reconcile.py) reconstructs event boundaries from archived Kp observations and checks the three services' notice times against individual predictions. Combined retains three of Native's 11 detections and gains 18, of which Bulletin also detects 17 using an eligible issue. Zero notice means no alert at least 12 hours before onset. The script also verifies the 13 paired comparisons in Table 14, the starting point for Figure 4, the historical gap patterns and the [shared bulletin counts](../experiments/comparisons/external/latency.csv). The paper source includes the same script under analysis/ for use with the fixed experiments.

The Overleaf project includes four vector figures, code to redraw them and the aggregate verification script. Use main.tex with pdfLaTeX and BibTeX. See [layout checks](layout.json) for this PDF.
