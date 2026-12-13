# Rebuild and check the calendar and historical experiments

This CPU workflow covers four main forecast directions, temporal tests on Wind and Dst, four solar-wind transfer panels, a user submission example and a score replay of the original 26 rows. It makes no live forecast. The [complementary checks](STUDIES.md) use the same environment to refit MagNet, recompute Ap and image comparisons, test one-reveal decisions and audit raw instrument records. Image training, additional horizons and the event archives have [separate workflows](README.md).

| Goal | Start here |
| --- | --- |
| Check the templates and split counts with no downloads | [Data guide](../docs/DATA.md) |
| Train and score on just D1, D2 or D3 | [One-dataset example](CALENDAR.md#run-one-dataset) |
| Try the missing-outcome analysis without data | [One missing value, two rankings](../examples/shared-verification/README.md) |
| Evaluate a new forecast on the main tasks | [Calendar guide and CSV interface](CALENDAR.md) |
| Train a model with the released splits | [Training example](../examples/fit/README.md) |
| Check the current studies against their public results | Run the steps below |
| Generate the 11 manuscript figures and compare their files | [Figure replay](FIGURES.md) |
| Compare the printed tables to an Overleaf ZIP or rebuild the event counts | [Manuscript check](TABLES.md) |
| Reweight the original D3 orbits while allowing for missing speeds | [Orbit sensitivity](../experiments/time-transfer/orbit-mix/README.md) |
| Verify Ap, MagNet, image scores, reveal decisions or parent instruments | [Companion study runner](STUDIES.md) |
| Refit the original release in its original environment | [v1.1.0 replay](README.md#original-v110-release) |

## 1. Install one CPU environment and run

From a short, fresh checkout of [SpaceWx-Bench](https://github.com/ZubinZhou/SpaceWx-Bench), use Python 3.11. The tested CPython build was 3.11.14. The lock names preserve the original experiment ID. Each includes the packages for all three tasks. The workflow sets single-threaded numerical libraries, downloads public sources and stops on an unverified input. No GPU, credentials or private project files are needed. The historical v1.1.0 workflow retains its own environment requirements.

**Linux x86-64** (tested with glibc 2.31, uv 0.9.26 and Python installed). Run from the repository root.

```sh
uv venv --python 3.11.14 .replay/py311
uv --no-cache pip install --python .replay/py311/bin/python --require-hashes --only-binary :all: -r reproduce/wheels/requirements-c2-linux64.lock
PY311="$PWD/.replay/py311/bin/python"
"$PY311" -B reproduce/replay_paper.py --run .replay/audit
```

**Windows x64** (PowerShell, with Python 3.11 on the launcher). A checkout near the drive root avoids long paths under the old replay kit.

```powershell
py -3.11 -m venv .replay/py311
$py311 = (Resolve-Path .replay/py311/Scripts/python.exe).Path
& $py311 -m pip install --require-hashes --only-binary :all: -r reproduce/wheels/requirements-c2-win64.lock
& $py311 -B reproduce/replay_paper.py --run .replay/audit
```

Use `PY311` below for that environment's executable. Each new run and each output file must have a fresh path.

## 2. Verify the records

The paper workflow runs the core calendars, [quarterly Dst decisions](../experiments/dst-history/decision/README.md), nine [training folds](../examples/fit/README.md), [MAE](../experiments/absolute-loss/README.md), [one-hour verification study](../experiments/time-transfer/review/README.md), [controlled Dst delivery test](../experiments/dst-history/decision/delivery/README.md), [training-support study](../experiments/training-coverage/README.md) and [joint error tolerances](../experiments/time-transfer/near-first.md). The last stage checks that changes to dates, choices, counts and missingness are rejected. Inspect these files in `.replay/audit`.

* **`paper-verification.json`** must say `passed`. It links the component checks, runtime and operating system. A missing final record means the run is incomplete.
* **`paper-comparison.json`** compares 75 tables with 284,278 CSV rows and 1,559,460 fields including JSON leaves. It distinguishes byte identity from numerical agreement.
* `verification.json` checks the underlying replay with 49 online or 47 offline steps and 29 evidence digests. `comparison.json` covers the first 52 tables. `absolute-comparison.json` covers the first 58.
* `review/verification.json` must match the public digest of all deterministic choices and random supports, across 95,190 windows. `review/minimum-check.json` covers the post hoc diagnostic.
* `delivery/checks.json` verifies 380,558 fields after recomputing 9,200 validation choices and their subsequent test losses.
* `training/checks.json` verifies the training masks, refits, prediction seals and scores. `training/scheduled-check.json` covers the separate post hoc analysis of the full schedule.
* `near-first/checks.json` verifies both constructed completions for each of 612 pairs including the four wider-range schedules. The verification reads no new data.
* `growth-check.json` tests the two partial-year products and two completed annual files with simulated changes.

The default uses a [fixed public ZIP](https://codeload.github.com/ZubinZhou/SpaceWx-Bench/zip/0a1e337420a216eac8a866370d43d25fda178049) from the [materials revision](https://github.com/ZubinZhou/SpaceWx-Bench/tree/0a1e337420a216eac8a866370d43d25fda178049/companions/time-transfer). It verifies 86 entries by SHA-256 before use. These include the core kit, seven historical checks, three Horizons tables and 75 [reference outputs](https://github.com/ZubinZhou/SpaceWx-Bench/tree/0a1e337420a216eac8a866370d43d25fda178049/companions/time-transfer/outputs). The seven result indices cover the [core](result-hashes.json), [quarterly decisions](decision-hashes.json), [absolute error](absolute-hashes.json), [verification](review-hashes.json), [delivery](delivery-hashes.json), [training](training-hashes.json) and [simultaneous tolerances](near-first-hashes.json) studies. The two later Dst forecast rosters are also available in the [pre-decision archive](https://github.com/ZubinZhou/SpaceWx-Bench/tree/7a51597120593c9b47b958a17b84ad726a972ce1/companions/time-transfer/outputs/dst-history).

The one-archive path reduces the number of GitHub requests after timeouts on individual files. `--individual` requests the files separately. Explicit input paths also disable automatic bundling. To prefetch the GitHub inputs separately from measurements, use the following commands. If you already have the fixed ZIP, add `--archive materials.zip` to the first command. The second command still needs network access for the provider observations.

```sh
PY311 -B reproduce/public_materials.py --out .replay/inputs
PY311 -B reproduce/replay_paper.py --run .replay/other --cache .replay/inputs --kit .replay/inputs/release.zip
```

Headers, row order, counts, blanks, categorical choices, target keys and all nine additional calendars must match. The only numerical allowances are below 10⁻⁸ for listed forecast columns and below 10⁻⁷ for designated floating-point outputs, including expectations for random review. Each changed study digest must bind to its actual checked forecast file.

To repeat the comparison and its tests without downloads, run these against completed outputs. The second command tests 64 invalid edits and twelve small floating-point changes in temporary copies.

```sh
PY311 -B reproduce/compare_results.py --near-first --run .replay/audit --reference .replay/audit/inputs/expected --out .replay/rechecked.json
PY311 -B reproduce/check_comparison.py --near-first --reference .replay/audit/inputs/expected
```

| Run path | What to inspect |
| --- | --- |
| `extended-inventory.json` | Unique checked identities, with the source checksum listing counted separately |
| `calendar/summary.csv` | Default issuance and fallback comparisons, including the D1 field-only alternative |
| `study/summary.csv` and `study/comparisons.json` | Fixed-model and different-model gaps, loss by availability group, sensitivity bounds |
| `median-scores/summary.csv`, `isolation.json` | A feature-only prediction exercise and tests for future reads |
| `folds/folds.json` and `fitted/checks.json` | Training and test splits, forecast agreement, tests of missing inputs and timing |
| `decision/choices.csv` and `decision/summary.csv` | Validation history, subsequent service choices and pooled errors |
| `wind-history/summary.csv`, `limits.csv`, `clock.csv` | Earlier +72 h folds, limits for nonnegative field magnitude and timing checks |
| `dst-history/summary.csv`, `denominator.csv`, `rotations.csv` | Separate +24 h folds, direct-to-service changes, and a post hoc storm diagnostic |
| `transfer/scores.csv`, `joint.json`, `recovery.csv` | Issuance phase, joint rankings and verification outages |
| `transfer/winners.csv`, `joint-winners.csv`, `winner-pairs.csv` | First places among three services and the direct tests of excluded combinations |
| `absolute/primary.csv`, `transfer.csv` and `decision.csv` | Which results change under absolute error |
| `review/summary.csv`, `mistakes.csv` and `minimum.csv` | One-hour recovery and the separate post hoc checks |
| `delivery/comparisons.csv`, `rotations.csv` | How a controlled delivery change affects the next quarter |
| `training/membership.csv`, `comparisons.csv`, `scheduled.csv` | What changes on measured and scheduled dates after expanding training support |
| `near-first/pairs.csv`, `summary.csv` | Simultaneous first-place tolerances and counts by mission on the existing schedules |
| `original/main.csv` and `original/original-check.json` | Scoring the original 26 rows under the unchanged v1.1.0 scorer |

The tasks use different units or weights. Never rank across datasets, leads or spacecraft. A missing target is never a zero. The [transfer notes](../experiments/time-transfer/README.md) explain why a complete ordering can depend on what fills an abstention.


For the additional experiments, continue with [replay_studies.py](STUDIES.md). Keep the completed `.replay/audit` directory. The supplementary runner rechecks the base tables before use.

## 3. Repeat offline

Keep `inputs` after the default full run. The verified kit is also copied to `calendar/artifacts`. Use the cached inputs and the same kit without further requests.

```sh
PY311 -B reproduce/replay_paper.py --run .replay/second --offline --cache .replay/audit/inputs --kit .replay/audit/inputs/release.zip
```

The main calendars use 219 Wind files, 16 OMNI2 files, 14 spacecraft files and two Horizons tables. Historical and transfer tests add 65 Wind files, 47 OMNI2 files, six spacecraft files, one provider checksum listing and one Horizons table. The `extended-inventory.json` file lists all 371 identities (367 observational files, one listing and three vector tables, 263,530,372 bytes). The earlier `input-inventory.json` omits the 22 additional OMNI2 files. Allow additional disk space for the environment, kit, training folds, references and intermediate results.

### Resume an interrupted online download

If the initial public archive was verified but an observation download stopped, keep the input directory. Choose a fresh result directory and omit `--offline` so the downloader can fetch missing observations. For the default paths in step 1 use

```sh
PY311 -B reproduce/replay_paper.py --run .replay/resumed --cache .replay/audit/inputs --kit .replay/audit/inputs/release.zip
PY311 -B reproduce/report_replay.py --run .replay/resumed --expected .replay/audit/inputs/expected
```

Continue with the new `--run` path. The figure, table and companion commands take `--inputs .replay/audit/inputs` for the original cache. The table and companion commands also accept `--expected .replay/audit/inputs/expected`. In companion commands `--cache` refers to the separate study downloads.

If a provider revises a file, preserve the failure and identify the filename and expected version. Use the exact archived bytes where provider terms permit. A new cutoff changes the study. Keep every training and test date.

### If an annual file grows

Two annual NASA COHO products were incomplete at the cutoff. For `wind_merged_hr2026.txt` the online reader reads the first 962,856 bytes (7,464 hours through 7 November 2026 UTC). For `solo_merged_hr2026.txt` it reads 686,880 bytes (5,088 hours through 31 July). Both readers require the original SHA-256 on those exact bytes. A later suffix cannot enter the cache. A truncated download, a changed line or a different encoding within the locked bytes fails verification. This only helps when the provider has preserved the entire historical prefix.

The other data files retain their original checks. Explicit local caches must already contain the exact snapshots. The reader does not trim or edit a user's files. Exercise both rules offline after a default replay with the following command. It uses artificial suffixes and byte changes in memory on the two files and two completed 2025 controls.

```sh
PY311 -B reproduce/check_archive_growth.py --cache .replay/audit/inputs --out .replay/growth-check.json
```

## 4. Reuse earlier runs

New users can skip this section. `verify_benchmark.py` with no study flag reproduces the earlier core workflow. `--extended` adds the quarterly and fitting studies and checks 52 tables. If those checks have already passed, append only the missing stages to the existing run. Use a fresh output for each and never overwrite previous checks.

```sh
PY311 -B experiments/absolute-loss/run.py --run .replay/audit
PY311 -B experiments/time-transfer/review/run.py --run .replay/audit
PY311 -B reproduce/check_review.py --run .replay/audit
PY311 -B experiments/dst-history/decision/delivery/run.py --run .replay/audit
PY311 -B experiments/training-coverage/run.py --run .replay/audit
PY311 -B experiments/time-transfer/near_first.py --run .replay/audit
PY311 -B reproduce/compare_results.py --near-first --download --run .replay/audit --reference .replay/audit/inputs/expected --out .replay/all-checked.json
```

The first command requires the extended replay and adds the six MAE tables. Skip it if `absolute-comparison.json` already passed. The second adds the five review tables. The fourth adds four delivery tables. The fifth adds six training tables. The sixth adds two tables on first-place tolerances. To stop at the 67- or 73-table version use `--delivery` or `--training`, respectively, in place of `--near-first` after the corresponding stage. The last command downloads only absent references. For an existing offline cache use `--cache CACHE` for the experiment scripts, `--offline` for MAE and `--reference CACHE/expected` without `--download` for comparison. These separate commands do not emit the consolidated paper receipt.

## Numerical and scientific boundaries

* The primary checks match the Windows reference hashes first. If the BLAS implementation changes the final bits of specified Ridge values, the code verifies a second [projection](../benchmark/issue_grid/numerical-lock.json) to eight decimal places with keys, masks and non-model fields preserved. It compares the actual Ridge files with the public predictions as well. Set `SPACEWX_STRICT_BYTES=1` to require byte identity for these primary references. The PVO trigonometric projection has its own [documented check](../experiments/time-transfer/leaderboard-design.md).
* The old v1.1.0 Windows refit requires its exact historical D1 prediction digest. A Linux refit can fail that requirement. The portable regression test compares each locally fitted D1 value with the 491 [registered forecasts](fixtures/d1-original.csv), verifies the kit's exact issue, label and prediction digests and uses the **registered forecasts** for scoring. D2 uses the exact refitted reference. D3 retains the original kit's numerical conventions. The 26 rows contain 130 checked error, contrast and interval values. Deep models are frozen forecast replays.
* The published timestamps describe an archival experiment. An availability proxy cannot prove the time a value reached a forecaster. The results are public and the scorer accepts externally generated CSVs. Successful execution verifies a computation, without certifying model training or historical receipt.
* Follow [provider terms and acknowledgements](../SOURCES.md). Raw downloads, private ledgers, persistence values and local environments stay out of Git.

## Report a reproduction

Optionally run `PY311 -B reproduce/report_replay.py --run .replay/audit`. Supply `--expected PATH` for a separate reference cache. This local command rechecks the tables and receipt digests. It prints a small JSON summary without raw values, paths, account names or host names. It sends nothing. The optional commit ID is for the current checkout, so report any local changes and verify that it matches the run. The summary cannot establish independence or prove a clean environment.

If you choose to share a result, review the summary and use the [public report template](../.github/ISSUE_TEMPLATE/reproduction.md). For a useful public report, include the source commit, OS and CPU architecture, Python version, chosen workflow, clean or cached status, first failing step or verification summary, and comparison counts. For a model submission also describe its training cutoff, admissible fields, missing-input handling, fallback, coverage and common-date score. Redact local paths and credentials. Do not upload observations, labels or environment dumps. A user report is distinct from the authors' own cross-machine tests.
