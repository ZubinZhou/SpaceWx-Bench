# SpaceWx-Bench scoring protocol

Start with the [unified calendar workflow](../reproduce/CALENDAR.md). The main paper uses `reproduce/run_calendar.py` with `replay`, `score`, `compare`, `summary`, `policies`, `absolute` and `winners`. Use a three-column UTC forecast file and the `-grid` task names. For missing outcomes use [shared rankings](../examples/shared-verification/README.md) or [prioritize verification](../reproduce/CALENDAR.md#prioritize-missing-verifications) with `winners --review-hours K`. The two technical guides below describe task-specific reconstruction and checks.

## D1 and D3 calendar upgrade

Use [the calendar guide and data description](issue_grid/README.md) to rebuild the Wind and cross-spacecraft inputs, run the independent checks and submit predictions. The three commands `wind-field-grid`, `psp-to-solo-grid` and `solo-to-psp-grid` use the same three-column header and a dedicated run directory. The original release commands remain available.

## D2 calendar upgrade

Use [the fixed calendar replay](dst_grid/README.md) and `--task dst-grid` for 8,760 scheduled issues, including 705 with incomplete inputs. It uses the [calendar submission template](origins/dst-grid.csv), a separate run directory, and `--fallback persistence` in paired comparisons. The protocol below describes the **original v1.1.0 tasks**. In particular, `--task dst` retains the original 8,055-issue subset and its registered reference.

## Reproduce the original v1.1.0 table

The benchmark scores D1 (Solar Wind Magnetic Field Forecasting), D2 (Geomagnetic Index Forecasting), and D3 (Cross-Spacecraft Wind Forecasting). D3 scores Solar Orbiter and Parker Solar Probe separately. Use the downloader from the repository root to obtain and extract the archive with its checksum-verified scorer, frozen forecasts and manifest. [Archive registry](../ARTIFACTS.json)

```sh
python reproduce/fetch_release.py core --extract .replay/kit
```

Run the reproduction command inside `.replay/kit` after installing the listed requirements. Use a short absolute path for replay outputs on Windows.

Use a short extraction path and fresh environments. Install r2/requirements-c1.txt into Python 3.9 (PY39), r2/requirements-c2.txt into Python 3.11 (PY311), and r2/requirements-figure.txt into a separate Python 3.9 (PLOT). PY311 also satisfies c5/core/requirements.txt. Pass absolute executable paths.

    PY39 -B benchmark.py reproduce --python-c2 PY311 --python-figure PLOT --run replay

Choose a new output directory. Default behavior fetches registered public files, checking source identity before scoring. For offline use add both --source-r2 PATH_TO_235_EXACT_FILES and --source-c5 PATH_TO_C5_CACHE. Optional --python-c5 selects a separate interpreter. Use a clean directory and an executable path for each environment. Source revisions can block the replay. Registered R2 scope excludes the unrecovered 2026 inputs. The D3 replay uses 14 exact annual files plus two verified ephemeris vector tables.

The command rebuilds R2 reference labels and scalar models, the D3 panel, source AR and Ridge models, and scores the other supplied forecasts. The registered [cross-spacecraft guide](c5/README.md) documents the optional Linux CPU refit. The D1 and D2 deep and image models are score replays from study forecasts. No proof of real-time delivery, pretraining independence or unseen test events is implied.

- main.csv and main.json contain 26 rows, including the D3 AR self-check and within-target control in each direction. Reference RMSE always uses the submitted model's matched issues.
- checks.json verifies 16 selected paper rows, the four complete origin templates and evaluator failure cases. expected_table.json is an independent numeric check only. No score uses it as input.
- r2/paper/ records the coverage experiment and figure. c5/frozen/ records the orbit comparisons and sensitivity sets. Verification files in each component document the rebuild. Study forecasts are exported in the uniform schema under examples/.
- On Windows one registered numerical realization has five final decimal differences of 1e-10 km/s in Ridge predictions. replay_c5.py retains daily_pairs.native.csv in that case, records both SHA-256 digests and all five changes, and restores only those final digits for the original evaluator. Any other difference fails closed. This adapter never changes truth, time, AR or persistence. Source and scoring code in r2/ and c5/ is preserved.

## Score a new model

Fill the prediction field of a CSV from origins/. Use the exact issue_utc,target_utc,prediction header, UTC timestamps such as 2023-01-01T00:00:00Z and one finite prediction per eligible issue, without changing times. Target times are fixed. From the repository root, set KIT to the extracted archive and REPLAY to the output directory from the reproduction step.

    PLOT -B benchmark/score.py --kit KIT --task psp-to-solo --run REPLAY --csv REPLAY/examples/c5-solo/last.csv --out persistence.json
    PLOT -B benchmark/score.py --kit KIT --task wind-field --run REPLAY --csv REPLAY/examples/c1/surya_plus_scalar_ridge.csv --out surya.json --partial

Use the corresponding command name with `--task`. The v1.1.0 evaluator writes the [registered release IDs](../README.md#datasets) to its score files.

Use a new destination for every result. Full coverage is required by default, including issues that lack future verification. For partial forecasts omit the missing rows and pass --partial. Duplicate, unregistered, time-shifted, empty, nonfinite and entirely unscorable submissions fail. Report eligible, submitted, scorable, matched and paired_issues_sha256. Compare methods only on identical valid origins with the same task. A partial score can reflect selection. The digest encodes the sorted matched UTC issue times as little-endian int64 nanoseconds since the Unix epoch.

| Dataset | Score command name | Forecast target and horizon | Eligible / verifiable | Reference | RMSE and 95% paired interval |
| --- | --- | --- | ---: | --- | --- |
| D1 | `wind-field` | Wind magnetic-field magnitude +72 h | 491 / 491 | Ridge96 | nT, issue weighted, 27-day calendar blocks |
| D2 | `dst` | Geomagnetic Dst +24 h | 8,055 / 8,055 | Tree | nT, issue weighted, 28-day calendar blocks |
| D3<br>PSP → Solar Orbiter | `psp-to-solo` | Local radial proton speed on Solar Orbiter +24 h | 443 / 381 | AR fit on PSP | km/s, 6 held-out orbits |
| D3<br>Solar Orbiter → PSP | `solo-to-psp` | Local radial proton speed on PSP +24 h | 268 / 224 | AR fit on Solar Orbiter | km/s, 11 held-out orbits |

Delta is submitted RMSE minus matched reference RMSE. A negative value favors the submitted model. For D3, the scorer averages squared errors within each orbit, weights represented orbits equally, and takes the square root. It resamples paired orbits 10,000 times. An interval with fewer than two groups is null. Orbit counts are small. In D3, supervision transfers between spacecraft, while inputs come from the target's own past through issue minus 2 h. local_ridge is a target-trained control.

## Compare two models

Use two CSV submissions and choose the registered reference as the fallback before scoring. The report gives each model's issuance, eligible and observed counts, the reference RMSE on each model's subset, paired forecast scores on the common observed rows, and paired fallback-policy scores on all eligible observed rows. For D1 and D2 it uses the original 27-day and 28-day paired procedures. For D3 it resamples test orbits. A negative A-minus-B error difference favors A on the reported scope.

```sh
python -B benchmark/compare.py --kit KIT --run REPLAY --task wind-field --a model-a.csv --b model-b.csv --fallback registered-reference --out comparison.json
```

Use `wind-field`, `dst`, `psp-to-solo` or `solo-to-psp` as the task. The same three-column header and exact UTC keys are required. Use nT for D1/D2 and km/s for D3. Omit an unissued row. An empty submission with just the header represents a model that issued nothing. `paired_forecast_scores` has no point estimate when there are no shared, observed rows. The fixed policy fills each unissued row with the task's registered prediction. The fallback and forecast comparisons answer different questions. [Runnable D3 example](../examples/compare-d3/README.md)

### D3 multi-horizon comparison

The default D3 scorer uses the registered 24-hour release. The opt-in comparison can also evaluate 48 and 72 hours on the original held-out orbits. It keeps the original input-eligible issue times and only includes a target hour that ends within the assigned orbit. A blank observed speed in the registry indicates missing verification. The supplementary 2026 and Helios cohorts are outside this entry point.

Build the double-checked registry and blank submission templates once from the public D3 source cache. This uses the released D3 Python requirements and the D3 daily pair file under `REPLAY/c5/base`. A full replay with default paths stores sources under `REPLAY/downloads-c5`. The Solar Orbiter onboarding replay stores them under `REPLAY/downloaded-inputs`. Use the corresponding path in place of `D3_CACHE`.

```sh
python -B benchmark/build_d3_horizons.py --kit KIT --run REPLAY --data D3_CACHE --out .replay/d3-horizons
python -B benchmark/compare.py --kit KIT --run REPLAY --task psp-to-solo --d3-horizons .replay/d3-horizons --a model-a.csv --b model-b.csv --fallback registered-reference --out comparison-24-48-72.json
```

Use the same three CSV columns for all leads. The `issue_utc,target_utc` pair is unique and determines the lead. One issue can have up to three rows. Fill the matching `d3-solo-origins.csv` or `d3-psp-origins.csv` template with forecasts. The registry and all fallback predictions are fixed. The builder verifies source hashes and the registered +24 h rows. It fits a source-spacecraft-only AR from the original training eligibility and cutoff at each longer lead, with equal weight per training orbit. The comparator verifies the resulting registry digest.

The JSON includes separate lead reports and a joint report. The joint report weights represented leads equally, then orbits equally within each lead, then rows equally within an orbit and lead. The common-forecast and fixed-fallback scopes get their own weights and denominators. The known-truth interval uses the same paired test-orbit draws across leads. If a represented lead has fewer than two test orbits on a scoring scope, the joint interval is null. `test_orbits_by_lead` reports the counts on that scope. `valid_orbit_draw_fraction` reports the fraction of 10,000 draws representing every participating lead when the orbit requirement is met. A scope that cannot run the bootstrap reports zero and an `interval_status` explaining why.

For D3 the conditional ranking calculation uses the QC range [125, 1,000] km/s for unknown truth. Every row verifying on the same target spacecraft and UTC target hour uses one physical speed. The shared interval is a sharp MSE-gap bound under this range. Multi-horizon results also give the independent-row bound. Exact rational arithmetic on the decimal values and count weights determines the sign of the endpoints. A strictly positive lower endpoint favors B throughout the range, a strictly negative upper endpoint favors A, and two exact zero endpoints give a tie. Any other interval that includes zero leaves the strict ranking unresolved. The bound describes sensitivity to missing truth. The sampling interval describes uncertainty on known truth.

`paired_issue_target_sha256` identifies the multi-horizon rows where both models issued a prediction and the target was observed. Sort by issue time and then target time, convert both UTC times to nanoseconds since the Unix epoch, and encode each pair consecutively as two little-endian signed 64-bit integers. `paired_issues_sha256` continues to encode only the issue column, including repeated issue times in the multi-horizon report. Each submission SHA-256 identifies the exact bytes parsed and scored for that submission.

## Provenance

Use the main branch wrappers with the extracted v1.1.0 kit. Its SHA256SUMS manifest covers the frozen kit, including data assets available through the release downloader. The SEP and CME extensions have separate event protocols. Preserve the original credits and terms. [Archived R2 sources](r2/DATA_SOURCES.md) · [Archived R2 citation](r2/CITATION.md) · [Archived cross-spacecraft core](c5/core/README.md) · [Archived forecast definition](c5/core/forecast_protocol.md) · [Archived cross-spacecraft models](c5/protocol.md)

## Compare fallback rules and model coverage

Use the [robustness guide](../experiments/coverage-robustness/README.md) after replay to reproduce the full policy and model tables. The extended scorer accepts an additional complete fallback CSV and decomposes the measured loss across four issuance groups. Try the [input-only example](../examples/calendar-external/README.md) for four new submissions, cutoff checks and public scoring.

The [three-entry example](../examples/shared-verification/README.md) demonstrates possible first places with shared verification. The [extended workflow](../reproduce/VERIFY.md) checks rolling historical fits, complete schedules, joint margins and the original release. The historical manifest in this source tree describes the original extracted kit. Use the wrappers documented here for the expanded benchmark.
