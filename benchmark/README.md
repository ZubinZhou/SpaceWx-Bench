# SpaceWx-Bench scoring protocol

The benchmark covers C1, C2 and C3, with two separately scored spacecraft targets for C3. The registered v1.1.0 archive calls the spacecraft task C5. Use the downloader from the repository root to obtain and extract the archive with its checksum-verified scorer, frozen forecasts and manifest. [Archive registry](../ARTIFACTS.json)

```sh
python reproduce/fetch_release.py core --extract .replay/kit
```

Run the reproduction command inside `.replay/kit` after installing the listed requirements. Use a short absolute path for replay outputs on Windows.

## Reproduce the paper table

Use a short extraction path and fresh environments. Install r2/requirements-c1.txt into Python 3.9 (PY39), r2/requirements-c2.txt into Python 3.11 (PY311), and r2/requirements-figure.txt into a separate Python 3.9 (PLOT). PY311 also satisfies c5/core/requirements.txt. Pass absolute executable paths.

    PY39 -B benchmark.py reproduce --python-c2 PY311 --python-figure PLOT --run replay

Choose a new output directory. Default behavior fetches registered public files, checking source identity before scoring. For offline use add both --source-r2 PATH_TO_235_EXACT_FILES and --source-c5 PATH_TO_C5_CACHE. Optional --python-c5 selects a separate interpreter. Use a clean directory and an executable path for each environment. Source revisions can block the replay. Registered R2 scope excludes the unrecovered 2026 inputs. The cross-spacecraft replay uses 14 exact annual files plus two verified ephemeris vector tables.

The command rebuilds R2 reference labels and scalar models, the C3 panel, source AR and Ridge models, and scores the other supplied forecasts. The registered [cross-spacecraft guide](c5/README.md) documents the optional Linux CPU refit. The C1 and C2 deep and image models are score replays from study forecasts. No proof of real-time delivery, pretraining independence or unseen test events is implied.

- main.csv and main.json contain 26 rows, including the C3 AR self-check and within-target control in each direction. Reference RMSE always uses the submitted model's matched issues.
- checks.json verifies 16 selected paper rows, the four complete origin templates and evaluator failure cases. expected_table.json is an independent numeric check only. No score uses it as input.
- r2/paper/ records the coverage experiment and figure. c5/frozen/ records the orbit comparisons and sensitivity sets. Verification files in each component document the rebuild. Study forecasts are exported in the uniform schema under examples/.
- On Windows one registered numerical realization has five final decimal differences of 1e-10 km/s in Ridge predictions. replay_c5.py retains daily_pairs.native.csv in that case, records both SHA-256 digests and all five changes, and restores only those final digits for the original evaluator. Any other difference fails closed. This adapter never changes truth, time, AR or persistence. Source and scoring code in r2/ and c5/ is preserved.

## Score a new model

Fill the prediction field of a CSV from origins/. Use the exact issue_utc,target_utc,prediction header, UTC timestamps such as 2023-01-01T00:00:00Z and one finite prediction per eligible issue, without changing times. Target times are fixed. From the repository root, set KIT to the extracted archive and REPLAY to the output directory from the reproduction step.

    PLOT -B benchmark/score.py --kit KIT --task c3-solo --run REPLAY --csv REPLAY/examples/c5-solo/last.csv --out persistence.json
    PLOT -B benchmark/score.py --kit KIT --task c1 --run REPLAY --csv REPLAY/examples/c1/surya_plus_scalar_ridge.csv --out surya.json --partial

The wrapper also accepts the archived `c5-solo` and `c5-psp` IDs. Score files from the original v1.1.0 evaluator use those IDs for C3.

Use a new destination for every result. Full coverage is required by default, including issues that lack future verification. For partial forecasts omit the missing rows and pass --partial. Duplicate, unregistered, time-shifted, empty, nonfinite and entirely unscorable submissions fail. Report eligible, submitted, scorable, matched and paired_issues_sha256. Compare methods only on identical valid origins with the same task. A partial score can reflect selection. The digest encodes the sorted matched UTC issue times as little-endian int64 nanoseconds since the Unix epoch.

|Task|Target and horizon|Eligible / verifiable|Reference|RMSE and 95% paired interval|
|---|---|---:|---|---|
|c1|Wind magnetic magnitude +72 h|491 / 491|Ridge96|nT, issue weighted, 27-day calendar blocks|
|c2|Kyoto Dst +24 h|8055 / 8055|Tree|nT, issue weighted, 28-day calendar blocks|
|c3-solo|Local radial proton speed on Solar Orbiter +24 h|443 / 381|AR fit on PSP|km/s, 6 held-out orbits|
|c3-psp|Local radial proton speed on PSP +24 h|268 / 224|AR fit on Solar Orbiter|km/s, 11 held-out orbits|

Delta is submitted RMSE minus matched reference RMSE. A negative value favors the submitted model. C3 averages squared errors within each orbit, weights represented orbits equally, then takes the square root. It resamples paired orbits 10,000 times. An interval with fewer than two groups is null. Orbit counts are small. C3 supervision transfers between spacecraft, while inputs come from the target's own past through issue minus 2 h. local_ridge is a target-trained control.

## Provenance

See [R2 sources](r2/DATA_SOURCES.md), [R2 citation](r2/CITATION.md), [C3 core](c5/core/README.md), [C3 forecast definition](c5/core/forecast_protocol.md) and [C3 models](c5/protocol.md). Preserve original data credits and terms. SHA256SUMS lists each shipped file except itself. Verify the outer archive digest independently. The SEP and CME extensions have separate event protocols.
