# Rebuild and check the calendar and historical experiments

This CPU workflow covers four main forecast directions, temporal tests on Wind and Dst, four solar-wind transfer panels, a user submission example and a score replay of the original 26 rows. It makes no live forecast. Image training, MagNet, Ap, additional horizons and the event archives have [separate workflows](../experiments/README.md).

| Goal | Start here |
| --- | --- |
| Try the missing-outcome analysis without data | [One missing value, two rankings](../examples/shared-verification/README.md) |
| Evaluate a new forecast on the main tasks | [Calendar guide and CSV interface](CALENDAR.md) |
| Check the current studies against their public results | Run the steps below |
| Refit the original release in its original environment | [v1.1.0 replay](README.md#original-v110-release) |

## 1. Install two CPU environments

Use a short, fresh checkout of [SpaceWx-Bench](https://github.com/ZubinZhou/SpaceWx-Bench). Run commands in the root. Use Python 3.9 for the legacy Wind estimator and Python 3.11 for the main workflow. The locks pin the numerical libraries and compiled wheels. Keep the older interpreter isolated. No notebook, GPU, account or credentials are needed.

On Linux x86-64 the tested builds are CPython 3.9.25 and 3.11.14 with glibc 2.31. Use two virtual environments with a current pip that supports their Python versions. Alternatively use uv 0.9.26 with installed interpreters.

```sh
uv venv --python 3.9.25 .replay/py39
uv venv --python 3.11.14 .replay/py311
uv --no-cache pip install --python .replay/py39/bin/python --require-hashes --only-binary :all: -r reproduce/wheels/requirements-c1-linux64.lock
uv --no-cache pip install --python .replay/py311/bin/python --require-hashes --only-binary :all: -r reproduce/wheels/requirements-c2-linux64.lock
PY39="$PWD/.replay/py39/bin/python"
PY311="$PWD/.replay/py311/bin/python"
"$PY311" -B reproduce/verify_benchmark.py --python-d1 "$PY39" --run .replay/audit
```

On 64-bit Windows use a short checkout path, such as a directory just below the drive root. In PowerShell with both Python versions on the launcher, run the following. Tested interpreter versions were 3.9.2 and 3.11.14.

```powershell
py -3.9 -m venv .replay/py39
py -3.11 -m venv .replay/py311
$py39 = (Resolve-Path .replay/py39/Scripts/python.exe).Path
$py311 = (Resolve-Path .replay/py311/Scripts/python.exe).Path
& $py39 -m pip install --require-hashes --only-binary :all: -r reproduce/wheels/requirements-c1-win64.lock
& $py311 -m pip install --require-hashes --only-binary :all: -r reproduce/wheels/requirements-c2-win64.lock
& $py311 -B reproduce/verify_benchmark.py --python-d1 $py39 --run .replay/audit
```

## 2. Verify the records

Use `PY311` below as a placeholder for that environment's executable. Each output must be new.

```sh
PY311 -B reproduce/compare_results.py --run .replay/audit --reference .replay/expected --download --out .replay/comparison.json
```

The optional download retrieves about 13 MB of [reference outputs](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/outputs) with [pinned hashes](result-hashes.json). Pass `--revision` and a full commit ID to request an earlier full-materials snapshot. Omit `--download` for an already extracted outputs directory. The comparison checks all 46 named tables including 191,308 CSV rows. Headers, row order, integer counts, blank fields, categorical decisions, target keys and all eight extra calendars must match. The only numerical allowances are below 10⁻⁸ for listed forecast columns and below 10⁻⁷ for specific floating-point outputs. Each changed study reference digest must bind to its actual checked forecast file. No score is recomputed from rounded values.

Inspect `verification.json` inside the run and `comparison.json` next to it. The first records the steps, timing and checks. The second distinguishes byte identity from numerical agreement. A missing final record is an incomplete run.

| Run path | What to inspect |
| --- | --- |
| `input-inventory.json` | Unique checked identities, with the source checksum listing counted separately |
| `calendar/summary.csv` | Default issuance and fallback comparisons, including the D1 field-only alternative |
| `study/summary.csv` and `study/comparisons.json` | Fixed-model and different-model gaps, loss by availability group, sensitivity bounds |
| `median-scores/summary.csv`, `isolation.json` | A feature-only prediction exercise and tests for future reads |
| `wind-history/summary.csv`, `limits.csv`, `clock.csv` | Earlier +72 h folds, limits for nonnegative field magnitude and timing checks |
| `dst-history/summary.csv`, `denominator.csv`, `rotations.csv` | Separate +24 h folds, direct-to-service changes, and a post hoc storm diagnostic |
| `transfer/scores.csv`, `joint.json`, `recovery.csv` | Issuance phase, joint rankings and verification outages |
| `transfer/winners.csv`, `joint-winners.csv`, `winner-pairs.csv` | First places among three services and the direct tests of excluded combinations |
| `original/main.csv` and `original/original-check.json` | Scoring the original 26 rows under the unchanged v1.1.0 scorer |

Three schedules use different units or weights. Never rank across datasets, leads or spacecraft. A missing target is never a zero. The [transfer notes](../experiments/time-transfer/README.md) explain why a complete ordering can depend on what fills an abstention.

## 3. Repeat offline

After a successful default run, retain `inputs` and `calendar/artifacts`. A replay can then use the same bytes without any requests.

```sh
PY311 -B reproduce/verify_benchmark.py --python-d1 PY39 --run .replay/second --offline --cache .replay/audit/inputs --kit .replay/audit/calendar/artifacts/AlphaSolar-Bench-v1.1.0.zip
PY311 -B reproduce/compare_results.py --run .replay/second --reference .replay/expected --out .replay/comparison-2.json
```

The primary calendars use 219 Wind, 16 OMNI2 and 14 spacecraft files plus two Horizons tables. The historical tests add 65 Wind files, 25 OMNI2 files, six spacecraft files, one provider checksum listing and one Horizons table. Altogether there are 345 observational files, one listing and three vector tables. The identities cover 200,270,980 bytes. Allow additional disk space for the two environments, intermediate time series and per-run checks. The kit, software, output references and acquisition logs are separate from the 349 identities.

If a provider revises a file, keep the failure and identify its filename and expected version. Fetching with a different cutoff changes the study. The exact previously retrieved cache can be supplied where provider terms permit. For an interrupted network run, reuse verified inputs with `--cache` and select a new run directory. No test or training dates are dropped to make downloads pass.

## Numerical and scientific boundaries

* The primary checks match the Windows reference hashes first. If the BLAS implementation changes the final bits of specified Ridge values, the code verifies a second [projection](../benchmark/issue_grid/numerical-lock.json) to eight decimal places with keys, masks and non-model fields preserved. It compares the actual Ridge files with the public predictions as well. Set `SPACEWX_STRICT_BYTES=1` to require byte identity for these primary references. The PVO trigonometric projection has its own [documented check](../experiments/time-transfer/leaderboard-design.md).
* The old v1.1.0 Windows refit requires its exact historical D1 prediction digest. A Linux refit can fail that requirement. The portable regression test compares each locally fitted D1 value with the 491 [registered forecasts](fixtures/d1-original.csv), verifies the kit's exact issue, label and prediction digests and uses the **registered forecasts** for scoring. D2 uses the exact refitted reference. D3 retains the original kit's numerical conventions. The 26 rows contain 130 checked error, contrast and interval values. Deep models are frozen forecast replays.
* The published timestamps describe an archival experiment. An availability proxy cannot prove the time a value reached a forecaster. The results are public and the scorer accepts externally generated CSVs. Successful execution verifies a computation, without certifying model training or historical receipt.
* Follow [provider terms and acknowledgements](../SOURCES.md). Raw downloads, private ledgers, persistence values and local environments stay out of Git.

## Report a reproduction

For a useful public report, include the source commit, OS and CPU architecture, Python versions, chosen workflow, clean or cached status, first failing step or verification summary, and comparison counts. For a model submission also describe its training cutoff, admissible fields, missing-input handling, fallback, coverage and common-date score. Redact local paths and credentials. Do not upload observations, labels or environment dumps. A user report is distinct from the authors' own cross-machine tests.
