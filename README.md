# Space Weather Forecast Benchmark

Evaluate historical space-weather forecasts on the same issue and target times. The benchmark measures accuracy on shared cases and tracks how often forecasts are issued, how often outcomes can be verified, and how a fixed fallback performs across the full roster.

[Datasets](#datasets) · [Quick start](#quick-start) · [Reproduce the evaluation](#reproduce-the-registered-evaluation) · [Full materials](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/full-materials/MATERIALS.md)

![Three observed data streams showing an SDO/AIA 193 Å solar image, the May 2024 Kyoto Dst storm profile, and September 2025 radial solar-wind speeds from Solar Orbiter and Parker Solar Probe.](docs/assets/benchmark-observations.png)

*Examples of real observations. The panels use separate historical periods. Gaps in the spacecraft traces are missing or filtered measurements.* [Figure sources and credits](docs/assets/benchmark-observations.md)

## Datasets

| Task | Forecast target | Lead | Eligible issues | Verifiable targets | Main archive streams |
| --- | --- | ---: | ---: | ---: | --- |
| **C1** | Magnetic-field magnitude at Wind (nT) | 72 h | 491 | 491 | Wind magnetic field and plasma, SDO/AIA imagery |
| **C2** | Kyoto Dst (nT) | 24 h | 8,055 | 8,055 | OMNI2 solar wind and Kyoto Dst, SDO/AIA imagery |
| **C5 Solar Orbiter** | Local radial proton speed (km/s) | 24 h | 443 | 381 | COHOWeb and JPL Horizons. Train on Parker Solar Probe, test on 6 Solar Orbiter orbits |
| **C5 Parker Solar Probe** | Local radial proton speed (km/s) | 24 h | 268 | 224 | COHOWeb and JPL Horizons. Train on Solar Orbiter, test on 11 Parker Solar Probe orbits |

The table uses the public evaluation rosters. C2 has 10,066 eligible cases in the full historical roster. Each evaluation reports issued forecasts and paired cases separately.

| Additional study | Target and cohort |
| --- | --- |
| **C3 proton onset** | GOES proton onset on the next UTC day. 830 labeled days, with 616 eligible after 72 quiet hours and 21 strict onsets |
| **C4 shock arrival** | Near-Earth shock arrival time. 58 confirmed single-source shocks and 39 timing pairs, including 16 qualifying updates |
| **MagNet independent check** | One-hour Dst forecasts. 25,266 issues with observations across 39 blocks, with 20,526 strict forecasts paired to the reference |

## Quick start

Use Python 3.11 in a fresh virtual environment. This example downloads the pinned benchmark kit, generates Solar Orbiter forecasts from public data, and scores both a full and a partial submission.

```sh
python reproduce/fetch_release.py core
python -m pip install -r examples/c5-solo/requirements.txt
python -B examples/c5-solo/onboard.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --run .replay/solar-orbiter-run
```

The run writes `score.json` and `score-complete-history.json` to `.replay/solar-orbiter-run/`. It pairs 381 issues when using all registered inputs and 304 when requiring complete input windows. [C5 example](examples/c5-solo/README.md)

To score your own forecast, use the registered times in [`benchmark/origins/`](benchmark/origins/) and a CSV with `issue_utc,target_utc,prediction`. After the C5 example run, score a new submission on the same Solar Orbiter task as follows. Add `--partial` if you issue on a subset of eligible cases.

```sh
python -B .replay/solar-orbiter-run/kit/benchmark.py score --task c5-solo --run .replay/solar-orbiter-run --csv my-forecasts.csv --out .replay/my-score.json
```

## Reproduce the registered evaluation

The public Windows x64 workflow rebuilds the registered scalar references and the 26 paired comparisons. Replace `PY39` and `PY311` with the paths of your Python 3.9 and 3.11 executables. The runner creates isolated environments and needs network access to retrieve the pinned dependencies and observations.

```sh
PY311 -B reproduce/fetch_release.py core
PY39 -B reproduce/public_reproduce.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --python39 PY39 --python311 PY311 --work .replay/run
```

The scores are saved to `.replay/run/replay/main.csv`. [Replay guide](reproduce/README.md) · [Submission contract](benchmark/README.md) · [Artifact registry](ARTIFACTS.json)

## Why compare forecasts on shared issues?

In the independent MagNet replay, the strict-input forecaster appeared to reduce RMSE by 1.149 nT when compared with a reference scored on every issue. On the 20,526 shared issues, its RMSE was 0.377 nT higher and the interval crossed zero. The reference RMSE fell by 1.526 nT on the shared roster. Reporting matched error and full-roster fallback separately makes that coverage effect visible. [MagNet protocol and results](experiments/magnet/README.md)

## Repository guide

| Directory | Start here for |
| --- | --- |
| [`benchmark/`](benchmark/) | Scoring code, task setup, registered issues and submission contract |
| [`reproduce/`](reproduce/) | Checksum-verified downloads and public replay |
| [`examples/`](examples/) | A complete forecast submission from public observations |
| [`experiments/`](experiments/) | Coverage masks, fallback, spatial controls, missing verification and the MagNet replay |

The [full-materials branch](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/full-materials/MATERIALS.md) holds the benchmark archives and supporting material. The [v1.1.0 release](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/tree/v1.1.0) remains available for exact replay. Released packages are pinned by commit and SHA-256 in [`ARTIFACTS.json`](ARTIFACTS.json).

## Citation and data terms

Project code is MIT licensed. Cite the benchmark and the providers whose observations or checkpoints you use. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
