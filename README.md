# SpaceWx-Bench

Evaluate space-weather forecasts on a fixed schedule. Each source file has one availability state across models, lead times and backups. When a file disappears, every affected forecast still has to be issued.

[**Starter ZIP**](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Start.zip) · [Task cards](docs/DATASETS.md) · [13 train/validation/test splits](experiments/development/manifest.csv) · [Notebooks](experiments/support/examples/notebooks/README.md) · [Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Reproduce](REPRODUCE.md)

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

## Which warnings disappear?

The Kp study keeps the service selected on validation, every model rank within five rosters, and every false alert of the selected service at each lead. Two searches remove the same number of bulletins.

| Timely detections by Linear | Intact | Maximize Brier loss | Maximize missed events |
|---|---:|---:|---:|
| 2025 · two files missing | 26 of 64 | 26 | 24 |
| 2026 · four files missing | 15 of 40 | 15 | 13 |

A timely warning must be issued at least 12 hours before onset and target any positive interval of the event. Require the first interval instead and neither period can lose two detections with false alerts fixed, even at the full two-run budget. These are historical simulations. Actual receipt is unknown.

[Open a case offline](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Choice.html) · [Check both minima with Python alone](paper/explorer/README.md) · [Test the four event rules](experiments/boundary/README.md) · [Enter your own Kp probabilities](experiments/choice/README.md#add-one-service-with-a-csv)

The [paper guide](paper/README.md) maps figures to data. The [study index](experiments/README.md) covers other comparisons. Keep restricted inputs local and follow [source terms](SOURCES.md). [Citation](CITATION.cff) · [Code licence](LICENSE) · [Contributing](.github/CONTRIBUTING.md)
