# SpaceWx-Bench | Start here

Run from the extracted folder containing this file with **64-bit CPython 3.11**. Keep output directories outside the code if you plan to share it. Each command writes to a new path. Choose a new output name to repeat it. If your environment calls Python `python3`, substitute that command throughout.

## Get a score offline

```sh
python -m spacewx list
python -m spacewx demo D5 --out trial
python -m spacewx demo D5 --model alternative --out second
python -m spacewx.selftest
```

Compare **trial/scores/scores.csv** and **second/scores/scores.csv** by period, clock, cycle and label source. Lower Brier loss is better. Both use 4,840 test decisions, including repeated forecasts for the same day. The first uses the latest value with a training-rate fallback. The second fits a smoothed event rate per value bin using dated training examples. These four commands need no packages, account, model download or accelerator. For a guided example open [D5.ipynb](D5.ipynb) with a Python kernel in this folder.

## Guided notebooks

[D1](D1.ipynb) · [D2](D2.ipynb) · [D3](D3.ipynb) · [D4](D4.ipynb) · [D5](D5.ipynb) · [D6](D6.ipynb) · [KP](KP.ipynb)

Run notebooks with the extracted root as working directory. For D1–D3 follow the local **prepare** step below. The other four work with just a Python kernel. The CLI does not require Jupyter.

## Choose a task

| Code | First available problem | Training and evaluation | Files you supply |
|---|---|---|---|
| D1 | Wind field magnitude, 72 h | 4 annual folds, 692 origins, 671 measured. Scalar inputs, nT | 219 pinned Wind files or use prepare |
| D2 | Dst, 24 h | 3 annual folds, 8,760 measured targets, nT | 16 exact annual OMNI2 files, 2010–25, or use prepare |
| D3 | Cross-mission radial speed, 24 h | 2 directions, train on source orbits. 419/522 Solar Orbiter and 349/818 Parker targets verified, km/s | 14 COHO files and two trajectory tables with receipts, or use prepare |
| D4 | Probability of Kp ≥ 5 in a three-hour bin | 46,784 training and 38,720 test rows | Ready offline |
| D5 | Probability of an X1+ peak that day | 5,848 training and 4,840 test rows | Ready offline |
| D6 | US 23 UTC observed F10.7 forecast at 21, 45, 69 h | Fixed rules on 3,012 uses. No training split. MAE in sfu | Ready offline |
| KP | D2 + D4, combine a classifier with a bulletin | 11,672 training and 9,664 test rows, 24 and 48 h, header clock | Ready offline |

Each row describes a supported experiment. For the other clocks, targets, longer historical series, solar images, storm classifiers and exact paper grids see the [research protocols](https://github.com/zubin-zhou/SpaceWx-Bench/blob/main/experiments/decisions/START.md). The KP example changes the prediction combiner. Fitting the underlying D2 classifier requires original inputs. No score pools tasks.

## Try your own model

Choose **CSV** or **Python**. Both use the same schedules. Replace D5 below with D4, KP or D6. Only D6 lacks a training file.

```sh
python -m spacewx export D5 --out inputs
```

Use train.csv to fit, test.csv for features and D5.csv as the blank template. Keep every key and the original row order. Fill the last column with probabilities from 0 through 1 or flux in sfu for D6. Save the completed template as mine/D5.csv. The sealed demo directory is immutable. To edit a demonstration copy its prediction CSV only, leaving seal.json behind.

```sh
python -m spacewx score D5 --submission mine --out evaluation
```

Python example with a new rule for KP. The native probability is a frozen prediction. Zero Kp is valid. The empty string means no bulletin.

```python
from spacewx import load_dataset

def fit(train):
    def one(row):
        p = float(row["native"])
        if row["kp_thirds"] == "":
            return p
        flag = int(row["kp_thirds"]) >= 15
        return 0.75*p + 0.25*flag
    return one

data = load_dataset("KP")
predictions = data.predict(fit, "mine-kp")
data.evaluate(predictions, "evaluation-kp")
```

Use `for train, cases in data.folds()` to inspect a fold. For bulletin tasks training rows and test cases use mapping keys. Test cases omit verification labels. In KP, D4 and D5 train with dated 2023–24 examples only, with the February 2025 embargo. Ignore unavailable training labels. Keep clock, cycle and lead explicit. Each forecast may read only that decision's row. D4 and D5 use cycles 0–3 in chronological order, fields value_0 through value_3 and ready times. Compare the GFZ and DGD Kp labels separately, and the science and edited flare proxies separately. The two clocks are printed eligibility and a five-minute archival allowance. All timestamps use UTC. Test labels are public and historical. A digest cannot prove blind submission or genuine delivery.

## Local scalar training

Install the locked CPU environment in a fresh Python 3.11 virtual environment. On Windows x86-64 use `reproduce/wheels/requirements-c2-win64.lock`. On Linux x86-64 use the following.

```sh
python -m pip install --require-hashes -r reproduce/wheels/requirements-c2-linux64.lock
python -m spacewx prepare D3 --out local/D3
python -m spacewx demo D3 --calendar local/D3 --out model
python -m spacewx export D3 --calendar local/D3 --out arrays
python -m spacewx orbit D3 --calendar local/D3 --submission model/predictions --out comparison
```

Run **prepare** once. It can retrieve the specified historical files and rejects different versions. For offline use append `--source PATH` pointing to a wind directory named wind, an OMNI2 directory or a spacecraft directory containing both annual files and receipts. Reuse a verified calendar with `--calendar`. A digest failure can mean the provider changed a file. Keep an exact local copy if allowed. Never relax a pin to obtain the same score. D2 requires original OMNI2 bytes. If unavailable use the packaged KP inputs or the [published storm summaries](https://github.com/zubin-zhou/SpaceWx-Bench/tree/main/experiments/checks). We cannot guarantee retrieval of past editions. Keep raw files, predictions derived from restricted observations, local folds and coverage tables private.

**For D1 or D2**, substitute the code in the first three task commands. The orbit command applies only to D3. The output contains an example model and scores, independently checked calendars and a folds directory. Export writes one NumPy NPZ per fold and blank CSV files. Use `numpy.load(path, allow_pickle=False)`. Train and test arrays have dimensions sample × 24 hours × channel in order t−25 through t−2. Masks mark finite readings. Derive preprocessing only from training rows. Preserve train_weight and group, particularly for spacecraft folds. The fold callback receives train.x, train.y, train.weight and train.channels. Its predictor receives one case.x, group and issue and target keys. Return a scalar in physical units or None to abstain. In a scalar CSV omit abstentions, retain issue_utc and target_utc, and keep both D3 direction files. Place completed files together in a new submission directory. Run **score** as above with the task and calendar.

The default scalar example fits a regularized linear model. `--model alternative` uses a six-reading mean where available. `--model torch` fits a small network if a supported local PyTorch is installed. These are integration examples. The score JSON includes calendar_summary with coverage, shared forecasts, policy RMSE and paired intervals. A negative RMSE difference favors the candidate.

D3 **orbit** separately compares against a 72 h forecast with a 400 km/s terminal fallback. The 24 h candidate replaces it on issued rows. Without a submission the published strict comparison runs. Orbit weights sum to one on the full calendar. Verified-only estimates reweight within observed orbits. The sensitivity interval assumes 125–1,000 km/s for unmeasured targets. The published reading-only diagnostic holds the fitted map constant on 349 and 193 paired cases and is independent of the submitted model. Never train on coverage or verification outputs.

## When a release goes missing

Install NumPy from the CPU lock above or use NumPy 2.2.6. A pure model must give the same answer for the same input. A function that updates its state across calls or reads unrelated rows violates this experiment.

```sh
python -m spacewx stress KP --model alternative --year 2025 --cap 33 --segments 2 --out kp-risk
python -m spacewx stress D6 --cap 98 --segments 2 --out radio-risk
python -m spacewx.selftest --stress
```

To test your own predictor, call `from spacewx.robust import stress`, then `stress(data, "my-risk", fit=fit, cap=33, segments=2)`. It seals alternatives before joining verification. See issued.json, report.json and trace.csv. The minimum uses a common list of at most cap releases in at most segments runs, ordered by eligible release slot. Reported gain is reference loss minus candidate loss. KP uses native as a fixed reference, re-evaluates your function for each ordered surviving bulletin, and requires the native prediction when none survives. The calibrated matched reference in the paper is a different comparison. KP rounds Brier differences to 1e−11 before equal lead weighting and multiplies the reduction by 1,000.

D6 stress covers 981 complete active release days, not all 1,004 days. Losing today's release produces zero paired gain. Losing the required older release removes its trend input before rerunning the predictor. Compare with current-value persistence. MAE differences are rounded to 1e−7 sfu. The default two-run minimum at cap 98 is about 0.650 sfu. To inspect an individual loss on the full calendar use `demo D6 --lose HASH` with a report ID from test.csv. In this illustration both services fall back to 100 sfu if the selected current release is lost. A missing earlier value clears the prior field. The 100 sfu reserve is an example, not an operational estimate.

## Reuse and credit

See [data sources and rights](SOURCES.md), [bulletin providers](docs/UPDATE-SOURCES.md), [radio sources](experiments/records/solar/SOURCES.md), [credits](experiments/episodes/CREDIT.md) and [licence](LICENSE). Retain attribution and source-specific restrictions. Original code is MIT. No receipt logs or restricted observations are provided. Internal replay does not demonstrate external adoption.

**Troubleshooting.** Run `python -m spacewx list` at the extracted root. For an existing output choose another directory. A provider error affects only that local task. Official paper comparisons, annual D2 validation and sensitivity intervals have their own [reproduction guide](https://github.com/zubin-zhou/SpaceWx-Bench/blob/main/REPRODUCE.md).
