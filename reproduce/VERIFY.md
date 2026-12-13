# Rebuild and check the calendar and historical experiments

This CPU workflow covers four main forecast directions, temporal tests on Wind and Dst, four solar-wind transfer panels, a user submission example and a score replay of the original 26 rows. It makes no live forecast. Image training, MagNet, Ap, additional horizons and the event archives have [separate workflows](../experiments/README.md).

| Goal | Start here |
| --- | --- |
| Try the missing-outcome analysis without data | [One missing value, two rankings](../examples/shared-verification/README.md) |
| Evaluate a new forecast on the main tasks | [Calendar guide and CSV interface](CALENDAR.md) |
| Train a model with the released splits | [Training example](../examples/fit/README.md) |
| Check the current studies against their public results | Run the steps below |
| Refit the original release in its original environment | [v1.1.0 replay](README.md#original-v110-release) |

## 1. Install one CPU environment and run

From a short, fresh checkout of [SpaceWx-Bench](https://github.com/ZubinZhou/SpaceWx-Bench), use Python 3.11. The tested CPython build was 3.11.14. The lock names preserve the original experiment ID. Each includes the packages for all three tasks. The workflow sets single-threaded numerical libraries, downloads public sources and stops on an unverified input. No GPU, credentials or private project files are needed. The historical v1.1.0 workflow retains its own environment requirements.

**Linux x86-64** (tested with glibc 2.31, uv 0.9.26 and Python installed). Run from the repository root.

```sh
uv venv --python 3.11.14 .replay/py311
uv --no-cache pip install --python .replay/py311/bin/python --require-hashes --only-binary :all: -r reproduce/wheels/requirements-c2-linux64.lock
PY311="$PWD/.replay/py311/bin/python"
"$PY311" -B reproduce/verify_benchmark.py --extended --run .replay/audit
```

**Windows x64** (PowerShell, with Python 3.11 on the launcher). A checkout near the drive root avoids long paths under the old replay kit.

```powershell
py -3.11 -m venv .replay/py311
$py311 = (Resolve-Path .replay/py311/Scripts/python.exe).Path
& $py311 -m pip install --require-hashes --only-binary :all: -r reproduce/wheels/requirements-c2-win64.lock
& $py311 -B reproduce/verify_benchmark.py --extended --run .replay/audit
```

Use `PY311` below for that environment's executable. Each new run and each output file must have a fresh path.

## 2. Verify the records

The extended run includes the original 46-table workflow, a [quarterly choice between Dst services](../experiments/dst-history/decision/README.md), nine [training folds](../examples/fit/README.md) and comparison with 52 public tables. Check for these files in `.replay/audit`.

* `verification.json` must report `passed` with 49 steps for a fresh online run or 47 offline. It includes per-step times and 29 evidence digests.
* `comparison.json` must report `passed` with 52 tables, 249,950 CSV rows and 984,216 checked fields including JSON leaves. It distinguishes byte identity from numerical agreement. A missing final record is an incomplete run.

The checker downloads about 16.5 MB of [reference outputs](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/outputs) with hashes pinned in [the main index](result-hashes.json) and [the six decision entries](decision-hashes.json). Supply `--revision` and a full materials commit ID to pin the requested revision as well. The two later Dst forecast rosters come from the [pre-decision archive](https://github.com/ZubinZhou/SpaceWx-Bench/tree/7a51597120593c9b47b958a17b84ad726a972ce1/companions/time-transfer/outputs/dst-history). Headers, row order, counts, blank fields, categorical choices, target keys and all nine additional calendars must match. The only numerical allowances are below 10⁻⁸ for listed forecast columns and below 10⁻⁷ for specific floating-point outputs. Each changed study reference digest must bind to its actual checked forecast file.

To retest the comparator alone, run the following against an existing extended replay. The second command tests 23 invalid edits and four small floating-point changes in temporary copies.

```sh
PY311 -B reproduce/compare_results.py --extended --run .replay/audit --reference .replay/audit/inputs/expected --out .replay/rechecked.json
PY311 -B reproduce/check_comparison.py --reference .replay/audit/inputs/expected
```

If you omit `--extended` the shorter workflow skips the quarterly study, training example and final comparison. Compare its 46 tables with `PY311 -B reproduce/compare_results.py --run .replay/audit --reference .replay/expected --download --out .replay/comparison.json`.

| Run path | What to inspect |
| --- | --- |
| `input-inventory.json` | Unique checked identities, with the source checksum listing counted separately |
| `calendar/summary.csv` | Default issuance and fallback comparisons, including the D1 field-only alternative |
| `study/summary.csv` and `study/comparisons.json` | Fixed-model and different-model gaps, loss by availability group, sensitivity bounds |
| `median-scores/summary.csv`, `isolation.json` | A feature-only prediction exercise and tests for future reads |
| `folds/folds.json` and `fitted/checks.json` | Training and test splits, forecast agreement, tests of missing inputs and timing |
| `decision/choices.csv` and `decision/summary.csv` | Validation history, subsequent service choices and pooled errors |
| `wind-history/summary.csv`, `limits.csv`, `clock.csv` | Earlier +72 h folds, limits for nonnegative field magnitude and timing checks |
| `dst-history/summary.csv`, `denominator.csv`, `rotations.csv` | Separate +24 h folds, direct-to-service changes, and a post hoc storm diagnostic |
| `transfer/scores.csv`, `joint.json`, `recovery.csv` | Issuance phase, joint rankings and verification outages |
| `transfer/winners.csv`, `joint-winners.csv`, `winner-pairs.csv` | First places among three services and the direct tests of excluded combinations |
| `original/main.csv` and `original/original-check.json` | Scoring the original 26 rows under the unchanged v1.1.0 scorer |

The tasks use different units or weights. Never rank across datasets, leads or spacecraft. A missing target is never a zero. The [transfer notes](../experiments/time-transfer/README.md) explain why a complete ordering can depend on what fills an abstention.


## 3. Repeat offline

Keep `inputs` and `calendar/artifacts` after the extended run. Then use the same bytes without further requests.

```sh
PY311 -B reproduce/verify_benchmark.py --extended --run .replay/second --offline --cache .replay/audit/inputs --kit .replay/audit/calendar/artifacts/AlphaSolar-Bench-v1.1.0.zip
```

The main calendars use 219 Wind files, 16 OMNI2 files, 14 spacecraft files and two Horizons tables. Historical and transfer tests add 65 Wind files, 47 OMNI2 files, six spacecraft files, one provider checksum listing and one Horizons table. The `extended-inventory.json` file lists all 371 identities (367 observational files, one listing and three vector tables, 263,530,372 bytes). The earlier `input-inventory.json` omits the 22 additional OMNI2 files. Allow additional disk space for the environment, kit, training folds, references and intermediate results.

If a provider revises a file, keep the failure and identify its filename and expected version. Fetching with a different cutoff changes the study. The exact previously retrieved cache can be supplied where provider terms permit. For an interrupted network run, reuse verified inputs with `--cache` and select a new run directory. No test or training dates are dropped to make downloads pass.

## 4. Check the absolute-error results

Use the same environment after the online extended run. This secondary analysis adds six tables without refitting or collecting further observations.

```sh
PY311 -B experiments/absolute-loss/run.py --run .replay/audit
PY311 -B experiments/absolute-loss/check_cli.py --run .replay/audit
```

Confirm `absolute/checks.json` and `absolute-comparison.json` inside the audit. The latter checks 58 tables with 250,745 CSV rows and 999,153 fields in total. Reference digests are in [the additional index](absolute-hashes.json). To recheck existing results without downloads, run `PY311 -B reproduce/compare_results.py --absolute --run .replay/audit --reference .replay/audit/inputs/expected --out .replay/all-checked.json`. For the offline workflow above, run `PY311 -B experiments/absolute-loss/run.py --run .replay/second --offline --cache .replay/audit/inputs` once the cache has all 58 references. [Details and limitations](../experiments/absolute-loss/README.md)

## Numerical and scientific boundaries

* The primary checks match the Windows reference hashes first. If the BLAS implementation changes the final bits of specified Ridge values, the code verifies a second [projection](../benchmark/issue_grid/numerical-lock.json) to eight decimal places with keys, masks and non-model fields preserved. It compares the actual Ridge files with the public predictions as well. Set `SPACEWX_STRICT_BYTES=1` to require byte identity for these primary references. The PVO trigonometric projection has its own [documented check](../experiments/time-transfer/leaderboard-design.md).
* The old v1.1.0 Windows refit requires its exact historical D1 prediction digest. A Linux refit can fail that requirement. The portable regression test compares each locally fitted D1 value with the 491 [registered forecasts](fixtures/d1-original.csv), verifies the kit's exact issue, label and prediction digests and uses the **registered forecasts** for scoring. D2 uses the exact refitted reference. D3 retains the original kit's numerical conventions. The 26 rows contain 130 checked error, contrast and interval values. Deep models are frozen forecast replays.
* The published timestamps describe an archival experiment. An availability proxy cannot prove the time a value reached a forecaster. The results are public and the scorer accepts externally generated CSVs. Successful execution verifies a computation, without certifying model training or historical receipt.
* Follow [provider terms and acknowledgements](../SOURCES.md). Raw downloads, private ledgers, persistence values and local environments stay out of Git.

## Report a reproduction

For a useful public report, include the source commit, OS and CPU architecture, Python version, chosen workflow, clean or cached status, first failing step or verification summary, and comparison counts. For a model submission also describe its training cutoff, admissible fields, missing-input handling, fallback, coverage and common-date score. Redact local paths and credentials. Do not upload observations, labels or environment dumps. A user report is distinct from the authors' own cross-machine tests.
