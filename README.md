# SpaceWx-Bench

**Evaluate space-weather forecasts on the same schedule, with the same information available to every model.** Six tasks cover solar wind, geomagnetic activity, flares and solar radio flux. In the Kp study, a bulletin can supply several forecasts and serve as a backup. Losing it removes every use across models and lead times.

[**Download the starter**](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Start.zip) · [Task cards & splits](docs/DATASETS.md) · [Notebooks](experiments/support/examples/notebooks/README.md) · [Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Replay a warning](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Choice.html) · [Reproduction guide](REPRODUCE.md)

## Get a score offline

Unzip the starter or clone this repository. Open a terminal in the folder containing `spacewx/`. Use CPython 3.11 and a new output directory. The first example needs only the standard library.

~~~sh
python -m spacewx demo D5 --out trial
~~~

Open **trial/scores/scores.csv**. Its 32 rows separate periods, timing rules, forecast cycles and label sources. Lower Brier loss is better. The 4,840 forecast decisions concern 605 target days. Repeated updates for the same day share a target.

## Can every rank stay fixed and warnings disappear?

Yes, in two historical replays. Removing **two bulletin files in 2025** reduced Linear's timely detections from 26 to 24 of 64 events. Removing **four in 2026** reduced them from 15 to 13 of 40. Every rank stayed fixed within each of five rosters. Every false alarm by the validation choice, Linear, stayed on the same target at each lead. These are simulated interruptions. Actual delivery is unknown.

**Check the two minimum lengths with Python alone.** Extract the [small warning kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Warnings.zip) and run `python audit.py`. Its [separate implementation](paper/explorer/README.md) checks 1,089,423 nonempty lists at or below the two minimum lengths using only the standard library.

[Download the offline explorer](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Choice.html) and open it in a browser. Or extract the **[choice kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Choice.zip)** and run from its root or this checkout. The starter covers the development tasks separately.

~~~sh
python -m pip install numpy==2.2.6
python experiments/development/ridge/witness.py
python experiments/choice/replay.py --panel fixed-year25 --lost 175 535 --out warning
~~~

Inspect `warning/events.csv` and `warning/services.csv`. [Compare all models](experiments/choice/README.md) · [Enter your own CSV](experiments/choice/README.md#add-one-service-with-a-csv) · [Check the minimum losses](experiments/development/ridge/README.md) · [Find the evidence for each figure](paper/README.md)

## Choose a task

| Task | Forecast | Reference workflow | Data for a new score |
|---|---|---|---|
| [D1](experiments/support/examples/notebooks/D1.ipynb) | Wind magnetic field magnitude | 72 h, four annual folds | Local Wind files |
| [D2](experiments/support/examples/notebooks/D2.ipynb) | Geomagnetic Dst | 24 h, three annual folds | Local OMNI2 files |
| [D3](experiments/support/examples/notebooks/D3.ipynb) | Radial solar wind speed | 24 h, two spacecraft directions | Local COHO and trajectory files |
| [D4](experiments/support/examples/notebooks/D4.ipynb) | Kp ≥ 5 in a three-hour bin | Four update cycles | Included |
| [D5](experiments/support/examples/notebooks/D5.ipynb) | X1+ flare peak day | Four update cycles | Included |
| [D6](experiments/support/examples/notebooks/D6.ipynb) | Observed F10.7 radio flux | 21, 45 and 69 h | Included |
| [KP](experiments/support/examples/notebooks/KP.ipynb) | D2 classifier plus D4 bulletin | 24 and 48 h | Included for the combiner |

D1–D3 have [offline practice examples and preparation instructions](START.md#local-scalar-training). Formal scores for new forecasts require matching local editions. [Check files and editions](docs/DATASETS.md#verify-local-editions). [Research protocols](experiments/decisions/START.md) cover additional horizons and event targets.

## Fit a model or test a ranking

Use the starter or checkout for these examples. The reference environment uses NumPy 2.2.6. Each command is independent.

~~~sh
python -m pip install numpy==2.2.6
python -m spacewx develop D5 --out fit-d5
python experiments/neural/predict.py D5 --out neural-d5
python experiments/stressnet/replay.py --period 2026 --out outage
~~~

| Goal | Where to look |
|---|---|
| Understand the training, validation and test split | [13 folds](experiments/development/manifest.csv) · [Export arrays or fit a model](docs/DATASETS.md#use-a-model) |
| Compare predictions | [Reference scores](docs/LEADERBOARD.md) · [Neural models, seeds and CPU costs](experiments/neural/README.md) |
| Replay the technical guide's paired comparison | [Common-list comparisons](experiments/pairs/README.md) · [Submit your own rule](experiments/support/examples/notebooks/Paired.ipynb) |
| Check a shared outage | [Seed results and lost reports](experiments/stressnet/README.md) · [Vary candidate order](experiments/stressnet/orders/README.md) |
| Trace a published result | [Study index](experiments/README.md) · [Paper checks](REPRODUCE.md) · [Editable source](paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) |

**How to read the outage example.** Open `outage/summary.csv` and `outage/files.csv`. Removing 21 reports flips three mean-loss rankings in the 2026 period. A gap in the eligible schedule makes that list two runs by file order but three by clock time. With strict clock continuity no list within this two-run budget flips all three. The search uses historical labels and cannot estimate outage frequency.

## Datasets

The [task cards](docs/DATASETS.md#task-cards) use D1, D2 and D3 for source identifiers C1, C2 and C5. SEP and CME have separate event protocols. See [source records](SOURCES.md) before redistributing inputs.

## Find the code

[Supporting files](experiments/support/README.support.md) include the original calendars, scoring, examples, weights and reproduction scripts. For scripts that expect these folders side by side at the root, [export an offline workspace](REPRODUCE.md#portable-workspace).

- [spacewx/](spacewx/README.md) contains the Python API, CLI, split logic and paired solver.
- [examples/notebooks/](experiments/support/examples/notebooks/README.md) and [examples/](experiments/support/examples/README.md) show how to train or submit a forecast.
- [experiments/](experiments/README.md) contains study scripts and result tables. [reproduce/](experiments/support/reproduce/README.md) contains archive and paper checks.
- [examples/tests/](experiments/support/examples/tests/README.md) checks the starter and the research extensions. [Contributing](.github/CONTRIBUTING.md) describes what to include with a model or correction.

Historical test periods have been examined. Real delivery logs are unavailable. Keep restricted observations and any outputs subject to provider restrictions local. Report scores by task and protocol. See [data terms](SOURCES.md), [provider credits](docs/UPDATE-SOURCES.md), [paper credits](paper/CREDIT.txt), [citation](CITATION.cff) and the [code licence](LICENSE).
