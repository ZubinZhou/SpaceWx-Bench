# SpaceWx-Bench

**Evaluate space-weather forecasts on the same schedule, with the same information available to every model.** Six tasks cover solar wind, geomagnetic activity, flares and solar radio flux. A linked Kp experiment tests what happens when multiple forecasts depend on the same bulletin.

[**Download the starter**](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Start.zip) · [Task cards & splits](docs/DATASETS.md) · [Notebooks](experiments/support/examples/notebooks/README.md) · [Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Reproduction guide](REPRODUCE.md)

## Get a score offline

Unzip the starter or clone this repository. Open a terminal in the folder containing `spacewx/`. Use CPython 3.11 and a new output directory. The first example needs only the standard library.

~~~sh
python -m spacewx demo D5 --out trial
~~~

Open **trial/scores/scores.csv**. Its 32 rows separate periods, timing rules, forecast cycles and label sources. Lower Brier loss is better. The 4,840 forecast decisions concern 605 target days. Repeated updates for the same day share a target.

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

D1–D3 have [offline practice examples and preparation instructions](START.md#local-scalar-training). Official scores for new forecasts require matching local editions. [Research protocols](experiments/decisions/START.md) cover additional horizons and event targets.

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
| Replay the paper's first figure | [Common-list comparisons](experiments/pairs/README.md) · [Submit your own rule](experiments/support/examples/notebooks/Paired.ipynb) |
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

Historical test periods have been examined. Real delivery logs are unavailable. Keep restricted observations, derived arrays and individual forecasts local. Report scores by task and protocol. See [data terms](SOURCES.md), [provider credits](docs/UPDATE-SOURCES.md), [paper credits](paper/CREDIT.txt), [citation](CITATION.cff) and the [code licence](LICENSE).
