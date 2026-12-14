# What does a forecast update add?

[Download the Review ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/revisions/SpaceWx-Bench-Review.zip) · [Published results and ZIP checksum](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/revisions) · [Fixed-rule analysis plan](revisions.md)

## Reproduce the two conditional studies

Verify the download against the SHA-256 on the results page. Extract only the outer ZIP to a short writable path. Use CPython 3.11 on Windows x64 or Linux x86-64, in a clean virtual environment. From the extracted folder run

```sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r requirements.txt
python -B review.py work
```

Only installation needs wheels. The experiment runs offline on CPU with no credentials or provider download. Every run requires a new output directory. Check for **work/complete.json**. Logs alone are insufficient. This is a replay of sealed predictions, losses and per-fold coefficients. The archive includes the earlier Paired ZIP unchanged.

| Question | Evidence under work/ |
| --- | --- |
| Where does the apparent Dst versus wind reversal occur? | `replay/base/scores/storm/risks.csv`, `matched.csv` and `mix.csv` in that folder |
| How much does either update add after the other? | `replay/second/scores.csv` and `intervals.csv` |
| Does the current radio forecast beat simple rules? | `replay/base/scores/radio/identity.csv` and `replay/base/scores/stress/intervals.csv` |
| How much comes from changing the number in a fixed rule? | `revisions/breakdown.csv`, `bands.csv`, `changed.tex` and `changed-rows.json` |
| Which earlier source was used? | `replay/base/scores/menu/sources.csv` and `replay/base/scores/views` |
| What if the report arrives late? | `replay/base/delivery/bounds.csv` and `examples.csv` |
| Where are the ten conditional tables? | Eight in `replay/base/paper`, one in `replay/second` and one in `revisions` |
| How do I make the two conditional plots? | With Matplotlib 3.9.4 run `python -B work/replay/tools/elements.py work/replay/base/scores work/replay/base/delivery graphics` |

## Fit a model through the public interface

For the full D6 refit, including a standalone implementation of four model variants, install the additional pinned wheels and run

```sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r refit.txt
python -B review.py trained --refit
python -B roundtrip.py trained/replay trained/standalone --verify-only
```

The standard-library `submitted.py` reads just `task.json`, `train.csv` and `test.csv` in one arm. It checks label release times and feature times and solves the standardized ridge problem by Cholesky factorization. A new process runs for each arm, annual split, lead and specification. Each process emits a file with `target_utc,lead,decision_utc,as_of_utc,prediction`. Both arms use the latest eligible reading as fallback when a pair is missing. The scorer reads the sealed outputs only after all 72 processes finish. The round trip compares 24,096 predictions with the archived values at tolerance 1e-8 sfu.

To try another predictor after the default replay, copy `submitted.py` outside the kit as `my_model.py`. Keep the positional input directory and output path. Replace `train_model` with a function that returns a predictor trained only on the supplied examples. Then use a new results directory.

```sh
python -B work/replay/base/source/experiments/increment/demonstrate.py work/replay/base/scores/views trial --model my_model.py
```

The same command without `--model my_model.py` exercises the included no-fit example. Check one prediction for each requested key and both arms. Never use the verification archive at prediction time. Run trusted code only. File boundaries and cutoff checks help catch mistakes. They cannot enforce isolation against a malicious participant. [Complete entry specification](https://github.com/ZubinZhou/SpaceWx-Bench/tree/5bab268e549e43200d859f7eda7a390184861538/experiments/increment)

The separate [raw D2 instructions](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/COVERAGE.md) cover the two focal tree arms. The 1975–2025 run only needs 63 annual OMNI2 files. A locked 2026 prefix is required for the extra period. Both paths are independent of `review.py`.

## Read the revision table

For the same target date, compare today's forecast with the most recent earlier issue eligible at today's cutoff. Common support is 982 and 976 days at 21 and 45 hours. The numerical field changes on 657 and 638 days. There is no earlier issue at 69 hours. Numerical replacement contributes zero when the forecast repeats or a comparison is unavailable.

In `breakdown.csv` the scheduled column `per_schedule` always divides by the entire calendar in `period`. The descriptive `within` column divides by the selected group size. An empty group has no conditional mean. `both` contains `repeated` and `revised`. The four disjoint states, including `no_current` and `no_prior`, sum to `all`. The direct comparison and the midpoint with the observation hold the support fixed. P and Q use earlier forecasts and observed history. Q fixes the level offset. P also learns a slope on the current level.

For each model, `total` is the change from adding a feature and fitting again, `number` holds the augmented rule fixed and replaces the prior number, and `rest` is the difference. The remainder includes changes from fitting, repeated numbers and the few days with no earlier forecast. It is not an estimate of unique information. A negative change means lower absolute error with the current field.

`bands.csv` provides separate joint bands for 16 exploratory contrasts at each choice of block size and alignment. All tests share previously inspected data. Calendar cutoffs describe archived eligibility. Actual receipt times and prospective performance remain open.
