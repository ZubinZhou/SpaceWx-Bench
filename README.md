# SpaceWx-Bench

**How much of a forecast ranking survives a different warning rule or a different mix of dates?** A single missing bulletin can change multiple forecasts. SpaceWx-Bench keeps every scheduled call, removes each file across all its uses and returns the smallest and largest attainable score differences together with the lists of files that produce them.

[English paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Enter a model](experiments/unified/README.md#bring-a-forecast) · [Evidence by figure](paper/README.md#locate-the-evidence) · [Task registry](docs/TASKS.md) · [Sources](SOURCES.md)

## One comparison from the paper

In 2025 MLP detects 24 geomagnetic events and Hinge detects 20. Separate extrema suggest Hinge could win by four. With a 5% cap on missing files in at most two runs, MLP always leads by one to five events on a common history. Requiring a warning for the onset bin permits a tie. Under 27-day block resampling with the worst shared outage recomputed in every draw, the original strict lead survives **248 of 999 draws**. [Inspect the event definitions](experiments/unified/stability/README.md) and [pair frequencies](experiments/unified/time/out/blocks.csv).

## Change the score or the outage pattern

At two runs T1 has 28 strict hit orders and 39 strict Brier orders in 110 comparisons. Only 15 agree strictly on the same winner. T2 has zero on hits and eight on Brier out of twelve. T3 has five on MAE and two on MSE out of six. [Same-pair contrasts](experiments/unified/scope/out/contrasts.csv) · [Physical references and delays](experiments/unified/scope/README.md)

![Counts by run limit and agreement of strict orders between two scores on each task.](paper/protocols.png)

## Change the time sample

![27-day retention of original orders. No T1 hit pair passes the 95% screen. Some T1 and T2 probability comparisons and T3 flux comparisons do.](paper/stability.png)

Each point follows one original strict order across paired resamples. The screen describes these historical dates. It has no simultaneous confidence interpretation. [Time study](experiments/unified/time/README.md) · [All block lengths](experiments/unified/time/out/summary.csv)

**Does the shortlist help?** Shared screening and intact ranking at equal size selected the same seven services for 2025 and four for February–September 2026. Voting with the retained services lost 114 equivalent false hours of utility in the first intact window and gained 111 in the second, relative to the earlier winner. [Source lists](experiments/unified/decision/README.md) · [Decisions made before seeing the target](experiments/unified/time/out/actions.csv)

## Run all three tasks

From the full checkout or extracted comparison kit use Python 3.11 and NumPy 2.2.6. Both commands run offline without a compiler. Choose new output folders.

~~~sh
python benchmark.py all --out examples
python benchmark.py core --out core
~~~

T1 covers Kp events, T2 flare days and T3 radio flux. The numbered core uses entrant-matched T2 fits. The all and matrix commands retain the broader D5 training fit. To rebuild the expanded cross-score results use the full checkout and an MSVC x64 shell with python benchmark.py study --out rebuilt. For paired time resampling and fixed decision rules use python experiments/unified/time/run_all.py time-out.

Open core/summary.csv for five evaluation windows and core/pairs.csv for margins and file indices. The [unified interface](experiments/unified/README.md) accepts your own option predictions for T1, T2 or T3 via prepare, compare and replay. KP calibrates on the union of negative targets alerted at either lead.

| Evaluation | Services | Separate extremes | Shared files | Interpretation |
|---|---:|---:|---:|---|
| T1 Kp events | 6 | 8/30 | 9/30 | One additional strict lead |
| T1 including time series and text | 11 | 13/110 | 28/110 | Includes six core services |
| T2 flare days | 4 | 0/12 | 0/12 | Only 22 verified positive days |
| T3 negative MAE | 4 | 0/6 | 5/6 | Within-lead pairing recovers all five |

Each pair contributes once per window at a 5% file cap and two missing runs. The expanded T1 analysis is in the [multi-score study](experiments/unified/scope/out/summary.csv). A strict lead applies to a specified historical calendar and scoring rule.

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
