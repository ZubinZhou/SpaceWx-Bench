# SpaceWx-Bench

[How this differs from other resources](experiments/value/COMPARISON.md) · [Run or enter a model](experiments/value/README.md) · [Access and Linux reproduction](docs/ACCESS.md)

Which information was available when a forecast was due? SpaceWx-Bench aligns archived observations, issued forecasts and verification labels across **seven development tasks**. Three reliability evaluations preserve the links between files, calls and events. The 67,028 test calls include repeated targets and unverified outcomes. The links preserve 33,935 alternative prediction options across 17,516 D5–D7 decisions, including keys with no eligible option.

[Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Offline comparison kit](kits/SpaceWx-Bench-Compare.zip) · [Task registry](docs/TASKS.md) · [Research tables and code](experiments/resource/README.md) · [Data terms](SOURCES.md)

Two warning services can issue identical alerts on every intact forecast. When the newest bulletin disappears, which service detects more events for the same false-alarm cost? The [backup comparison](experiments/certify/options/README.md) varies how the services treat an older edition. [Table 1 and source notes](experiments/value/COMPARISON.md) explain which records make the replay possible.

![Seven development tasks and three linked evaluations](paper/atlas.png)

## Start here

[Data card](docs/DATA_CARD.md) · [Metadata](docs/dataset.jsonld) · [Event timelines and statistical checks](experiments/validation/README.md)

From a checkout or the extracted [Compare kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Compare.zip), use Python 3.11 and new output directories. Tables use the standard library. Install NumPy 2.2.6 for the other examples.

~~~sh
python benchmark.py tables --out tables
python benchmark.py audit --out review
python benchmark.py enter D7 --out development
python benchmark.py enter R2 --out alerts
~~~

For a new service, inspect **alerts/report/summary.csv** and replay a limiting case from **alerts/report/witnesses.json**. The scorer applies the same file losses and alert rules to both services.

Open **review/README.md** for the version audit and replay. **tables/table3.csv** reconstructs the development table from released scores. **tables/cells.csv** identifies the source of every numeric entry. [Edit one model file](experiments/value/entry.py) and pass it with `--model my.py`. D4–D7 and R1–R3 work offline after setup. D1–D3 need a full checkout and [verified upstream editions](experiments/value/README.md#which-editions-can-i-obtain).

[Task registry](docs/TASKS.md) · [All folds](experiments/resource/registry.csv) · [Image-only Surya comparison](experiments/resource/surya/README.md) · [CSV interface](experiments/certify/README.md)

| Development task | Verification | Reliability evaluation |
|---|---|---|
| D1 Wind field magnitude | RMSE at 72 h | — |
| D2 Dst | RMSE at 24 h | — |
| D3 Cross-spacecraft speed | Orbit-weighted RMSE in each direction | — |
| D4 Kp bulletin updates | Brier by cycle, clock and label | — |
| D5 Flare outlooks | Daily X1+ probability | R2 merges three updates and uses matched training rows |
| D6 F10.7 | MAE at 21, 45 and 69 h | R3 keeps complete issues |
| D7 Combined Kp | Brier at 24 and 48 h | R1 pairs leads and counts one hit per event |

The [join table](experiments/resource/bridge.csv) maps each development decision to its test option count. R1–R3 correspond to stored codes T1–T3. D7 uses KP in the development CLI. The legacy all and matrix commands retain the wider D5 training fit.

## What changes a comparison?

Choosing the last Kp update for each target without checking the issue time admits future versions on 7,841 of 9,648 R1 calls. It reverses three of twelve Brier comparisons in a four-service check. No timely-hit comparison reverses. The Brier reversals depend on the sampled dates. Requiring archive modification as well as issue eligibility changes no selected file in these two windows. [Version audit and limits](experiments/value/README.md#what-the-version-experiment-measures)

![Two roles for one flux report and the timing of Kp editions](paper/backup.png)

On 981 complete issues, adding the issued F10.7 prediction reduces short-history ridge MAE by 0.367 sfu. With the preceding 27 days available the reduction is 0.025 sfu and its paired interval spans zero. The shared interruption test applies to the short history only. [Reproduce the comparison](experiments/resource/tests/README.md). Either history ridge or Chronos-2 can win when both use the same short history. [Model controls](experiments/resource/model/metrics.csv) · [Shared endpoints](experiments/resource/pairs)

On R2, MLP gains one hit relative to the latest outlook and adds seven false days. The mean Brier difference is uncertain. On the 22 X1+ days, MLP loss exceeds the latest outlook by 0.144 (95% interval 0.029 to 0.259). [Day-level decomposition](experiments/resource/rare/brier.csv)

![Forecast gains by history and flare loss by target day](paper/inputs.png)

On R1, the MLP leads Hinge by one to five timely detections in 2025 under shared removal. A stricter onset rule permits a tie. The strict advantage survives 248 of 999 paired 27-day draws after optimizing the outage within each draw. [Full protocol study](experiments/unified/README.md) · [Time sensitivity](experiments/unified/time/README.md)

Results concern historical records. Archive clocks do not establish operational delivery times. Independent model retraining on D1–D3 requires matching upstream editions. Provider terms apply.

## How much notice did the forecast give?

Two episodes reached the same maximum Kp. Linear and MLP gave 42 hours of notice for one and only 3 hours for the other. A lead of 24 hours to a later bin can be too late for a 12-hour warning before onset. The [paired checks](experiments/validation/README.md) also show how a longer history changes the contribution of the forecast field across model families.

![Peak events and ordering under alternate protocols](paper/flare.png)

Run `python benchmark.py validate --out checks` offline. The optional `--nonlinear` flag requires scikit-learn. See checks/contrasts.csv and checks/events/timeline.csv.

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

**Per-lead thresholds, six services.** Separate score ranges certify 8 of 30 strict detection leads. Accounting for the [files each event depends on](experiments/certify/shared/method_summary.csv) recovers all 17 found under shared outages, but only 19 of 30 exact worst margins. [Read the paper and check each table](paper/README.md#locate-the-evidence).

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
