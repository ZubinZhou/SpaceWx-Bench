# SpaceWx-Bench

[**Download the starter kit**](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Start.zip) · [Choose a task](START.md) · [Example notebook](D5.ipynb) · [Check Appendix O](experiments/checks/README.md)

Unzip the starter kit and open a terminal in the extracted folder.

## When can the same missing reports change three rankings?

[Shared outage study](experiments/stressnet/README.md) · [All paired ranges](experiments/stressnet/results/ranges.csv) · [Joint counts](experiments/stressnet/results/joint.csv)

From the starter root with Python 3.11 and NumPy 2.2.6 replay a list of 21 missing NOAA reports. Inspect **joint-demo/summary.csv** for the three seed-specific contrasts and their mean. The ranking switches under the mean losses on all three tasks. This example takes two runs in eligible file order but three if gaps break a run. The result depends on candidate selection and fallback.

~~~sh
python experiments/stressnet/replay.py --period 2026 --out joint-demo
~~~

## Run a pretrained neural model

[Neural models, costs and paired comparisons](experiments/neural/README.md) · [Scores](experiments/neural/results/scores.csv) · [Validation and training costs](experiments/neural/results/cost.csv)

From the extracted root with Python 3.11 and NumPy, run the following. No PyTorch installation or new data is needed for the four packaged tasks. Try D4, D5, D6 or KP and choose a new output directory each time.

~~~sh
python experiments/neural/predict.py D5 --out first-neural
~~~

The example uses one validation-selected seed-specific checkpoint. The study reports all three seeds separately and their mean loss. For D1–D3 use local inputs and retrain. The original paper results keep their original training protocols.

## Train a model on historical data

[Task cards and split rules](DATASETS.md) · [Notebook](Develop.ipynb) · [Reference scores](LEADERBOARD.md) · [Contribute](CONTRIBUTING.md)

D4, D5, D6 and the linked KP task include training, validation and test inputs. D1–D3 offer artificial practice windows offline and use pinned local observations for scoring. Use CPython 3.11 with NumPy 2.2.6 for the reference examples.

~~~sh
python -m spacewx splits D5
python -m spacewx develop D5 --out first-fit
python -m spacewx export-splits D5 --format npz --out arrays-d5
~~~

For D5 expect **2,832 train / 2,544 validation / 4,840 test**. Inspect first-fit/selection.json and first-fit/scores/scores.csv. Test exports omit verification labels. Read [how to fit your own model](DATASETS.md#use-a-model) before comparing results.

To work outside this folder, install from the extracted root with **python -m pip install .** or download the [wheel](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/spacewx_bench-2026.12.17-py3-none-any.whl) and run **python -m pip install spacewx_bench-2026.12.17-py3-none-any.whl**. The wheel needs NumPy. PyArrow and PyTorch are optional for Parquet and DataLoader respectively. For a standard-library demonstration see below.

## Run the standard-library example

Run this with CPython 3.11.

~~~sh
python -m spacewx demo D5 --out trial
~~~

Inspect **trial/scores/scores.csv** for X1+ flare-day probabilities, by clock, cycle and verification source. Replace D5 with D4, D6 or KP and choose a fresh output directory to try another offline task. Submit a CSV or write a Python function. D1–D3 additionally need the locked CPU environment and matching source observations. [See what is included](START.md#choose-a-task).

## Would both models keep their ranking if they lost the same reports?

With NumPy 2.2.6 installed, reproduce the first figure and check the two endpoint lists offline.

~~~sh
python -m spacewx paper --out paper-test
python -m spacewx replay paper-test
~~~

Inspect **paper-test/summary.csv**. In 2025 the joint forecast beats a fitted mixture on every allowed list of up to 33 Kp bulletins missing in at most two runs. With no run limit the order can reverse. Both statements concern a historical archive. [Compare your own model](Paired.ipynb) · [All pairs and tests](experiments/pairs/README.md) · [Input and submission guide](START.md)

**When do forecast updates help?**

[Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable source](paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Six tasks](experiments/decisions/START.md) · [Reproduce](REPRODUCE.md) · [Data terms](SOURCES.md)

One missing bulletin can change dozens of forecasts. How many missing files would erase the gain from an update? When a model improves after receiving a day of observations, how much does it gain from better access to a value it already had?

SpaceWx-Bench keeps the predictions due, eligible input versions and backup choices together. Compare models on the same schedule. Change a deadline, an observation or a fallback and see which decisions change.

## Bring your own forecasts

[Download the 28 KB tool](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/Forecast-Runs.zip) · [Three CSV files](experiments/episodes/GUIDE.md) · [Notebook](experiments/episodes/Start_here.ipynb)

Do 33 missing reports matter more in one interruption or two? In a 2025 geomagnetic comparison, one run leaves a gain of 0.597 Brier points per thousand. Two runs can turn that gain into a loss of 0.232. The same evaluator also handles daily electricity demand. The tool writes a local HTML report with coverage, lead scores and a worst-case list of missing releases.

[Reproduce the study](experiments/episodes/README.md) · [When a shortcut suffices](experiments/episodes/OUTAGES.md) · [Why better scores may not mean earlier warnings](experiments/episodes/STORMS.md)

## Try a decision

[Save the interactive outage audit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Outages.html) and open it locally. Change the tolerated number of missing reports or the minimum useful gain. Inspect and export a set of missing files that attains the minimum. No account, network access or installation is needed to use the saved page.

To check the examples on a CPU, download the repository and run this command at its root with CPython 3.11. It uses only the standard library.

~~~sh
python -IBS replay.py linked
~~~

| Test on a historical Kp probability forecast | Shortcut | Shared replay |
|---|---:|---:|
| Lose up to 33 of 664 reports in 2025. Add the effects of isolated losses. | +0.307 | **−1.131** |
| Lose up to 5 of 544 reports in 2026. Give each lead its own worst set. | −0.044 | **+0.250** |

Positive means a lower Brier loss for the update, in thousandths. The shared calculation uses one set of missing reports for the 24 and 48 h forecasts and removes missing backups too. The examples use the header clock. See [all clocks and controls](experiments/linked/RESULTS.md) and [when a shortcut works](experiments/linked/METHOD.md).

## Choose an experiment

| Goal | Where to start |
|---|---|
| Recompute the main comparisons | [Download the 28 MB kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Linked.zip) · [Run it](experiments/linked/README.md) · [Cross-platform checks](paper/platforms.json) |
| Submit a Kp rule and check the scorer from outside | [Two-function example](examples/kp-client/README.md) · [Fitted model](experiments/linked/example/participant.py) |
| Bring your own reports or change the cutoff | [New schedule](experiments/linked/README.md) · [Thresholds and replayable files](experiments/thresholds/README.md) |
| Separate information from model access | [Same observation, two input paths](experiments/linked/ROUTE.md) · [Weights and hourly data requirements](experiments/linked/TRAIN.md) |
| Count storms once at the same false alarm cost | [Matched warning study](experiments/onsets/README.md) · [Day-level alerts and spacecraft coverage](experiments/alerts/METHODS.md) |
| Change the importance of lead times | [Open the saved weights page locally](paper/Weights.html) · [Scoring interface](scoring/SCORING.md) |

For a standard-library participant example run `python -IBS replay.py demo`. Compare the 36 rows in `demo/comparison.csv` and use the [participant guide](experiments/decisions/README.md) to change the model.

## Tasks and scope

| ID | Forecast target | Question |
|---|---|---|
| D1 | Wind magnetic field magnitude | Did the update cover a gap or improve an existing prediction? |
| D2 | Dst, Kp and magnetic storm events | Which observations help detect a disturbance or anticipate its onset? |
| D3 | Solar wind speeds at Parker Solar Probe and Solar Orbiter | Did the new reading or the new fit help? |
| D4 | Geomagnetic forecasts and warnings | Does timing within a day improve warning quality? |
| D5 | Large solar flares | How much of a forecast revision should be accepted? |
| D6 | Solar radio flux | Can several leads withstand the same failures? |

D1, D2 and D3 use source identifiers C1, C2 and C5 respectively. A separate electricity demand study tests shared backup decisions. These are retrospective studies. Actual receipt times are unknown. Restricted observations and some individual forecasts are excluded. [Task calendars and access conditions](experiments/decisions/START.md) distinguish aggregate replay, scoring a submission and refitting. Retain [provider credits](docs/UPDATE-SOURCES.md) and [paper credits](paper/CREDIT.txt).
