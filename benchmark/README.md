# SpaceWx-Bench scoring protocol

The benchmark scores **Wind |B|** (near-Earth solar-wind magnetic-field magnitude), **Dst** (geomagnetic disturbance storm time index), and **Cross-spacecraft wind speed** (local radial proton speed). The wind-speed task scores Solar Orbiter and Parker Solar Probe separately. Use the downloader from the repository root to obtain and extract the archive with its checksum-verified scorer, frozen forecasts and manifest. [Archive registry](../ARTIFACTS.json)

```sh
python reproduce/fetch_release.py core --extract .replay/kit
```

Run the reproduction command inside `.replay/kit` after installing the listed requirements. Use a short absolute path for replay outputs on Windows.

## Reproduce the paper table

Use a short extraction path and fresh environments. Install r2/requirements-c1.txt into Python 3.9 (PY39), r2/requirements-c2.txt into Python 3.11 (PY311), and r2/requirements-figure.txt into a separate Python 3.9 (PLOT). PY311 also satisfies c5/core/requirements.txt. Pass absolute executable paths.

    PY39 -B benchmark.py reproduce --python-c2 PY311 --python-figure PLOT --run replay

Choose a new output directory. Default behavior fetches registered public files, checking source identity before scoring. For offline use add both --source-r2 PATH_TO_235_EXACT_FILES and --source-c5 PATH_TO_C5_CACHE. Optional --python-c5 selects a separate interpreter. Use a clean directory and an executable path for each environment. Source revisions can block the replay. Registered R2 scope excludes the unrecovered 2026 inputs. The cross-spacecraft replay uses 14 exact annual files plus two verified ephemeris vector tables.

The command rebuilds R2 reference labels and scalar models, the cross-spacecraft panel, source AR and Ridge models, and scores the other supplied forecasts. The registered [cross-spacecraft guide](c5/README.md) documents the optional Linux CPU refit. The Wind |B| and Dst deep and image models are score replays from study forecasts. No proof of real-time delivery, pretraining independence or unseen test events is implied.

- main.csv and main.json contain 26 rows, including the cross-spacecraft AR self-check and within-target control in each direction. Reference RMSE always uses the submitted model's matched issues.
- checks.json verifies 16 selected paper rows, the four complete origin templates and evaluator failure cases. expected_table.json is an independent numeric check only. No score uses it as input.
- r2/paper/ records the coverage experiment and figure. c5/frozen/ records the orbit comparisons and sensitivity sets. Verification files in each component document the rebuild. Study forecasts are exported in the uniform schema under examples/.
- On Windows one registered numerical realization has five final decimal differences of 1e-10 km/s in Ridge predictions. replay_c5.py retains daily_pairs.native.csv in that case, records both SHA-256 digests and all five changes, and restores only those final digits for the original evaluator. Any other difference fails closed. This adapter never changes truth, time, AR or persistence. Source and scoring code in r2/ and c5/ is preserved.

## Score a new model

Fill the prediction field of a CSV from origins/. Use the exact issue_utc,target_utc,prediction header, UTC timestamps such as 2023-01-01T00:00:00Z and one finite prediction per eligible issue, without changing times. Target times are fixed. From the repository root, set KIT to the extracted archive and REPLAY to the output directory from the reproduction step.

    PLOT -B benchmark/score.py --kit KIT --task psp-to-solo --run REPLAY --csv REPLAY/examples/c5-solo/last.csv --out persistence.json
    PLOT -B benchmark/score.py --kit KIT --task wind-field --run REPLAY --csv REPLAY/examples/c1/surya_plus_scalar_ridge.csv --out surya.json --partial

The wrapper supports the task names below. The v1.1.0 evaluator writes the [registered release IDs](../README.md#datasets) to its score files.

Use a new destination for every result. Full coverage is required by default, including issues that lack future verification. For partial forecasts omit the missing rows and pass --partial. Duplicate, unregistered, time-shifted, empty, nonfinite and entirely unscorable submissions fail. Report eligible, submitted, scorable, matched and paired_issues_sha256. Compare methods only on identical valid origins with the same task. A partial score can reflect selection. The digest encodes the sorted matched UTC issue times as little-endian int64 nanoseconds since the Unix epoch.

| Task | Score command name | Forecast target and horizon | Eligible / verifiable | Reference | RMSE and 95% paired interval |
| --- | --- | --- | ---: | --- | --- |
| Wind \|B\| | `wind-field` | Wind magnetic-field magnitude +72 h | 491 / 491 | Ridge96 | nT, issue weighted, 27-day calendar blocks |
| Dst | `dst` | Geomagnetic Dst +24 h | 8,055 / 8,055 | Tree | nT, issue weighted, 28-day calendar blocks |
| Cross-spacecraft wind speed<br>PSP → Solar Orbiter | `psp-to-solo` | Local radial proton speed on Solar Orbiter +24 h | 443 / 381 | AR fit on PSP | km/s, 6 held-out orbits |
| Cross-spacecraft wind speed<br>Solar Orbiter → PSP | `solo-to-psp` | Local radial proton speed on PSP +24 h | 268 / 224 | AR fit on Solar Orbiter | km/s, 11 held-out orbits |

Delta is submitted RMSE minus matched reference RMSE. A negative value favors the submitted model. For cross-spacecraft wind speed, the scorer averages squared errors within each orbit, weights represented orbits equally, and takes the square root. It resamples paired orbits 10,000 times. An interval with fewer than two groups is null. Orbit counts are small. Supervision transfers between spacecraft in the wind-speed task, while inputs come from the target's own past through issue minus 2 h. local_ridge is a target-trained control.

## Provenance

See [Archived R2 sources](r2/DATA_SOURCES.md), [Archived R2 citation](r2/CITATION.md), [Archived cross-spacecraft core](c5/core/README.md), [Archived forecast definition](c5/core/forecast_protocol.md) and [Archived cross-spacecraft models](c5/protocol.md). Preserve original data credits and terms. SHA256SUMS lists each shipped file except itself. Verify the outer archive digest independently. The SEP and CME extensions have separate event protocols.
