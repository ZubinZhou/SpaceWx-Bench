# SpaceWx-Bench

[Task registry](docs/TASKS.md) · [Scores, outages and physical references](experiments/unified/scope/README.md)

**When does a ranking survive a change in the evaluation protocol?** A single missing bulletin can affect several forecasts. Keep every scheduled call, remove the file across all its uses and compute the smallest and largest score differences on common histories. The evaluator returns an example file list for each endpoint.

[Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Enter a model](experiments/unified/README.md#bring-a-forecast) · [Evidence by figure](paper/README.md#locate-the-evidence) · [Sources](SOURCES.md)

## Compare the scoring rules

At a 5% file budget and two missing runs, T1 gives 28 strict hit comparisons and 39 strict Brier comparisons out of 110. Only 15 agree strictly on the same winner. T2 gives zero on hits and eight on Brier out of twelve. T3 gives five on MAE and two on MSE out of six. [Inspect each pair](experiments/unified/scope/out/contrasts.csv).

## Follow the same comparisons

On geomagnetic warnings, matching outages establishes **28 strict leads instead of 13** in 110 pair-window comparisons. Of the 15 additions, 14 remain strict after changing the quiet gap, one after requiring a warning for the onset bin, and one after allowing up to four missing runs. The last two survivors are different pairs. No reference lead holds under all twelve hit protocols.

![For 15 new leads, each row follows one winner and rival through twelve protocols and a disturbance omission check.](paper/stability.png)

Each block fixes the quiet gap and alert rule. Columns limit missing runs to two, four or any number. The last column counts omissions that remove the lead. [Inspect the pairs](experiments/unified/stability/out/tracking.csv) · [Protocol definitions](experiments/unified/stability/README.md)

**Does this help next year?** With eleven services, [shared screening and intact ranking](experiments/unified/decision/README.md) selected the same seven services for 2025 and the same four for February–September 2026 at equal list size. Both retrospective tests used previously inspected records.

[Paired time blocks and fixed decisions](experiments/unified/time/README.md) show how those conclusions depend on the dates. None of the 28 strict T1 hit orders survives at least 95% of the 27-day block draws. Voting with the shortlist loses utility against the source winner in 2025 and gains it in 2026 on intact inputs.

## Run all three tasks

From the full checkout or extracted comparison kit use Python 3.11 and NumPy 2.2.6. Both commands run offline without a compiler. Choose new output folders.

~~~sh
python benchmark.py all --out examples
python benchmark.py core --out core
~~~

T1 covers Kp events, T2 flare days and T3 radio flux. The numbered core uses entrant-matched T2 fits. The all and matrix commands use the D5 fits from the paper. To rebuild the expanded cross-score results use the full checkout and an MSVC x64 shell with python benchmark.py study --out rebuilt.

Open core/summary.csv for five evaluation windows and core/pairs.csv for margins and file indices. The [unified interface](experiments/unified/README.md) accepts your own option predictions for T1, T2 or T3 via prepare, compare and replay. KP calibrates on the union of negative targets alerted at either lead.

| Evaluation | Services | Separate extremes | Shared files | Interpretation |
|---|---:|---:|---:|---|
| T1 Kp events | 6 | 8/30 | 9/30 | One additional strict lead |
| T1 including time series and text | 11 | 13/110 | 28/110 | Includes six core services |
| T2 flare days | 4 | 0/12 | 0/12 | Only 22 verified positive days |
| T3 negative MAE | 4 | 0/6 | 5/6 | Within-lead pairing recovers all five |

Each pair contributes once per window at a 5% file cap and two missing runs. The expanded KP analysis is in the [full matrix](experiments/unified/matrix/out/matrix.csv). A strict lead applies to a specified historical calendar and scoring rule.

![Strict leads, possible ties and both signs for two, four or unlimited runs. Strict leads fall from 28 to 3 on expanded KP and from 5 to 2 on D6.](paper/runs.svg)

[Thresholds](experiments/unified/matrix/out/alarm.csv) · [Fallback policies](experiments/unified/transfer/out/kp_changes.csv) · [Refitting and drift](experiments/unified/transfer/out/hist_rates.csv) · [Cyclone onsets](experiments/unified/transfer/out/ep_summary.csv)

## Supporting datasets and controls

The development splits and upstream studies below support separate experiments. Use --per-lead with KP demo or compare for a separate allowance at each lead. This control yields 17 strict leads among 30 core comparisons. Joint calibration is the default in the repository and comparison kit.

## Start with a question

| I want to… | Start here |
|---|---|
| Score forecasts offline | [Starter ZIP](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Start.zip) · [First score](#get-a-score-offline) |
| Compare my model against another | [Input and CSV contract](experiments/unified/README.md#bring-a-forecast) · [Comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Compare.zip) |
| Check the paper's claims | [Reproduce the three-task study](experiments/unified/README.md) · [Table map](paper/README.md#locate-the-evidence) |

## Choose a track

| Goal | Inputs | Where to begin |
|---|---|---|
| Train on chronological splits | D1–D3 need matching upstream files. D4–D6 and linked Kp use offline records. | [Task sizes, labels and clocks](docs/DATASETS.md) · [13 splits](experiments/development/manifest.csv) |
| Compare baselines | Ridge, tree and neural results with matched calendars | [Model guide](experiments/neural/README.md) · [Costs](experiments/neural/results/cost.csv) |
| Replay shared outages | Kp warnings, D5 flare days and D6 radio flux | [Export features, submit a CSV and replay](experiments/unified/README.md#bring-a-forecast) |

## Per-lead control experiments

Two services issue the same probabilities on every intact Kp call. Change only what happens when an older bulletin becomes the active input. Either service can now win. At 48 false-alert hours per timely detection, their score difference ranges from **−24 to +48** equivalent hours in the 2025 window and **−18 to +93** in 2026. The sign change concerns the combined score. [Check the backup example](experiments/certify/options/README.md) or [train from versioned CSVs](experiments/certify/options/README.md#use-the-version-export-with-your-own-model).

**Which comparisons survive?** Separate score ranges certify 8 of 30 strict detection leads. Accounting for the [files each event depends on](experiments/certify/shared/method_summary.csv) recovers all 17 found under shared outages, but only 19 of 30 exact worst margins. [Read the paper and check each table](paper/README.md#locate-the-evidence).

**When does intact ranking miss every winner?** At equal list size, Top-K loses on at least one legal list in 11 of 48 historical settings. Ten occur at the strictest validation cap and none at the default 5%. Five persist without Base as a candidate. [Check the same-window comparison and threshold controls](experiments/certify/rosters/README.md).

When screening on [shifts of archive gaps](experiments/certify/replay/README.md), using a backup changes which services survive screening. This control uses archive shifts for selection as well as evaluation. Its 2025 shortlist matches intact Top-K.

## One outage, two ways to judge a forecast

In the 2025 geomagnetic warning replay, Residual detects **29** episodes to Linear's **26**. Remove 19 shared files and that becomes **24 to 25**. Residual also covers **126 fewer false target hours**. The same outage changes the detection ranking and shows why the cost of false alerts matters.

Give one timely hit the value of 48 false-alert hours. Comparing services on the same outage instead of allowing each its own worst or best list narrows the shortlist from **3 to 2** in 2025 and **5 to 2** in 2026. The 2025 exclusion has only six hours of margin. [Inspect all 24 settings](experiments/certify/options/tables/grid/gates.csv). On [radio flux](experiments/certify/options/tables/d6/summary.csv), sharing files within each lead already gives the same shortlist as sharing across leads.

From the checkout or extracted comparison kit, use Python 3.11 and a fresh output folder. Replace KP with D5 for flare days or D6 for radio flux.

~~~sh
python -m pip install numpy==2.2.6
python experiments/certify/run.py demo KP --out trial-kp
~~~

Read `trial-kp/report/summary.csv` for the margins and `trial-kp/report/witnesses.json` for the files and alerts. Run `python experiments/certify/shared/verify.py` to check the 240 published Kp minima.

## Get a score offline

Extract the starter, or clone this repository. In the folder containing `spacewx/`, run this flare example with Python 3.11. It needs only the standard library and a fresh output folder.

~~~sh
python -m spacewx demo D5 --out trial
~~~

Open **trial/scores/scores.csv**. Lower Brier loss is better. The 4,840 forecasts concern 605 target days. Compare rows with the same period, timing rule and label source.

## Datasets

| Tasks | Forecast | Data for new scores |
|---|---|---|
| [D1](experiments/support/examples/notebooks/D1.ipynb) · [D2](experiments/support/examples/notebooks/D2.ipynb) · [D3](experiments/support/examples/notebooks/D3.ipynb) | Wind magnetic field, Dst, cross-spacecraft wind speed | [Matching local editions](docs/DATASETS.md#verify-local-editions) for formal scores. [Practice offline](START.md#local-scalar-training). |
| [D4](experiments/support/examples/notebooks/D4.ipynb) · [D5](experiments/support/examples/notebooks/D5.ipynb) · [D6](experiments/support/examples/notebooks/D6.ipynb) | Three-hour Kp, X1+ flare peak day, F10.7 radio flux | Derived records included |
| [KP](experiments/support/examples/notebooks/KP.ipynb) | Combine a D2 classifier and D4 bulletins | Combiner inputs included |

[Train or submit a model](docs/DATASETS.md#use-a-model) · [Reference scores](docs/LEADERBOARD.md) · [Neural baselines and costs](experiments/neural/README.md) · [Python API](spacewx/README.md)

For bulletin models, [controlled training inputs](experiments/controls/README.md) screen two archive dates and isolate the clock flag. [Dst history controls](experiments/episodes/replication/README.md) evaluate the role of the last reading.

## Explore the evidence

- [Detection curves and warning costs](experiments/cost/README.md) show what changes as the outage budget grows.
- [Ranking and policy sensitivity](experiments/choice/README.md) documents the fixed-roster comparisons.
- [Other protocols and studies](experiments/README.md) use their own calendars and eligibility rules.

The [paper guide](paper/README.md) maps figures to data. The [study index](experiments/README.md) covers other comparisons. Keep restricted inputs local and follow [source terms](SOURCES.md). [Citation](CITATION.cff) · [Code licence](LICENSE) · [Contributing](.github/CONTRIBUTING.md)
