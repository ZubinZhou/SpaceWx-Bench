# SpaceWx-Bench

**What happens when every forecast service loses the same bulletin?** SpaceWx-Bench links each file to the forecasts that use it, including backups. Remove the file once, keep every scheduled forecast, and replay which alerts change.

[Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Six task cards](docs/DATASETS.md) · [13 train/validation/test splits](experiments/development/manifest.csv) · [Notebooks](experiments/support/examples/notebooks/README.md) · [Reproduce](REPRODUCE.md)

## Start with a question

| I want to… | Start here |
|---|---|
| Score forecasts offline | [Starter ZIP](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Start.zip) · [First score](#get-a-score-offline) |
| Compare my model against another | [Input and CSV contract](experiments/certify/README.md#bring-a-model) · [Comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Compare.zip) |
| Check the paper's claims | [Replay a reversal and verify the bounds](experiments/certify/shared/README.md) · [Table map](paper/README.md#locate-the-evidence) |

## Choose a track

| Goal | Inputs | Where to begin |
|---|---|---|
| Train on chronological splits | D1–D3 need matching upstream files. D4–D6 and linked Kp use offline records. | [Task sizes, labels and clocks](docs/DATASETS.md) · [13 splits](experiments/development/manifest.csv) |
| Compare baselines | Ridge, tree and neural results with matched calendars | [Model guide](experiments/neural/README.md) · [Costs](experiments/neural/results/cost.csv) |
| Replay shared outages | Kp warnings, D5 flare days and D6 radio flux | [Export features, submit a CSV and replay](experiments/certify/README.md#bring-a-model) |

## Identical forecasts can hide opposite decisions

Two services issue the same probabilities on every intact Kp call. Change only what happens when an older bulletin becomes the active input. Either service can now win. At 48 false-alert hours per timely detection, their score difference ranges from **−24 to +48** equivalent hours in the 2025 window and **−18 to +93** in 2026. The sign change concerns the combined score. [Check the backup example](experiments/certify/options/README.md) or [train from versioned CSVs](experiments/certify/options/README.md#use-the-version-export-with-your-own-model).

**Which comparisons survive?** Separate score ranges certify 8 of 30 strict detection leads. Accounting for the [files each event depends on](experiments/certify/shared/method_summary.csv) recovers all 17 found under shared outages, but only 19 of 30 exact worst margins. [Read the paper and check each table](paper/README.md#locate-the-evidence).

**When does intact ranking miss every winner?** At equal list size, Top-K loses on at least one legal list in 11 of 48 historical settings. Ten occur at the strictest validation cap and none at the default 5%. Five persist without Base as a candidate. [Check the same-window comparison and threshold controls](experiments/certify/rosters/README.md).

In a separate [archive replay](experiments/certify/replay/README.md), using a backup changes which services survive screening. The 2025 shortlist matches intact Top-K and offers no extra selection gain in 2026.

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
