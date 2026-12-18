# SpaceWx-Bench

**What happens when every forecast service loses the same bulletin?** SpaceWx-Bench links each file to the forecasts that use it, including backups. Remove the file once, keep every scheduled forecast, and replay which alerts change.

[Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Six task cards](docs/DATASETS.md) · [13 train/validation/test splits](experiments/development/manifest.csv) · [Notebooks](experiments/support/examples/notebooks/README.md) · [Reproduce](REPRODUCE.md)

## Start with a question

| I want to… | Start here |
|---|---|
| Score forecasts offline | [Starter ZIP](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Start.zip) · [First score](#get-a-score-offline) |
| Compare my model against another | [Input and CSV contract](experiments/certify/README.md#bring-a-model) · [Comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Compare.zip) |
| Check the paper's claims | [Replay a reversal and verify the bounds](experiments/certify/shared/README.md) · [Table map](paper/README.md#locate-the-evidence) |

## One outage, two ways to judge a forecast

In the 2025 geomagnetic warning replay, Residual detects **29** episodes to Linear's **26**. Remove 19 shared files and that becomes **24 to 25**. Residual also spends **126 fewer hours** in false alert. The same outage changes the detection ranking and shows why the cost of false alerts matters.

Give one timely hit the value of 48 false-alert hours. Comparing services on the same outage instead of allowing each its own worst or best list narrows the shortlist from **3 to 2** in 2025 and **5 to 2** in 2026. The 2025 exclusion has only six hours of margin. [Inspect other objectives and model pairs](experiments/certify/shared/gates.csv).

From the checkout or extracted comparison kit, use Python 3.11 and a fresh output folder. Replace KP with D5 for flare days or D6 for radio flux.

~~~sh
python -m pip install numpy==2.2.6
python experiments/certify/run.py demo KP --out trial-kp
~~~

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

## What does an interruption cost?

Use Python 3.11 and NumPy 2.2.6 in this repository or the [extracted kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Choice.zip). Open index.html in either new folder. The bilingual reports work offline.

~~~sh
python experiments/cost/profiles.py KP --out storms
python experiments/cost/profiles.py D5 --out flares
~~~

Change the file budget to see minimum detections, false coverage on that list and paired differences. [Submit forecasts](experiments/cost/README.md#compare-your-forecasts) · [Retrain controls](experiments/cost/README.md#rebuild-the-study) · [Fixed-budget API](experiments/fair/README.md)

In the 2026 replay Linear detects more events than Base on every allowed list. On one list it detects 11 events to Base's nine, yet misses all four events peaking at Kp seven or above. Base detects two of those four. The [same-list results](experiments/cost/tables/crossplay.csv) include the false coverage and notice. These are historical tests.

## Audit a model with rankings held fixed

Download the [joint evaluation kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Choice.zip) or use this checkout. With Python 3.11 and NumPy 2.2.6, try an example on two missing files.

~~~sh
python experiments/choice/entrant.py joint --demo --panel fixed-year25 --lost 175 535 --out view
~~~

Open **view/index.html** offline in English or Chinese. For exact bounds, use a C++17 compiler and replace the panel and file options with `--compare linear`. Use a new output folder. [Submit your own probabilities](experiments/choice/README.md#add-one-service-with-a-csv) · [Read the report](experiments/boundary/README.md#read-a-joint-report) · [Open a case without Python](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Choice.html)

## Which warnings disappear?

The Kp study selects Linear on validation. Each comparison holds five roster orders and Linear's false alerts fixed at both leads.

| Timely detections | Intact | Worst Brier loss | Most missed events |
|---|---:|---:|---:|
| 2025 · two files missing | 26 of 64 | 26 | 24 |
| 2026 · four files missing | 15 of 40 | 15 | 13 |

A warning must precede onset by at least 12 hours and target a positive bin. Requiring the first bin rules out both two-event losses. On common 2026 dates, updating both fit and cutoffs reduces the worst additional loss from two to zero, while intact detections fall from 14 to eight. [Compare policies on one list](experiments/boundary/tables/paired.json). All results are retrospective. Actual delivery is unknown.

The [paper guide](paper/README.md) maps figures to data. The [study index](experiments/README.md) covers other comparisons. Keep restricted inputs local and follow [source terms](SOURCES.md). [Citation](CITATION.cff) · [Code licence](LICENSE) · [Contributing](.github/CONTRIBUTING.md)
