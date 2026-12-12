# SpaceWx-Bench

**A benchmark for space weather forecasts under unequal coverage.**

**Wind |B|** forecasts near-Earth solar-wind magnetic-field magnitude. **Dst** forecasts the geomagnetic disturbance storm time index. **Cross-spacecraft wind speed** evaluates transfer of local radial solar-wind speed forecasts between Parker Solar Probe (PSP) and Solar Orbiter. Two separately scored event extensions cover next-day solar energetic particle (SEP) onsets and near-Earth shock arrival associated with coronal mass ejections (CME).

A forecast can be missing, or it can exist while the verifying observation is missing. The benchmark records both kinds of coverage on a fixed list of eligible forecast times and compares methods on the same issue and target times. When every eligible issue has an observation, a fixed fallback lets us score the whole list even if a model skips some issues. Where observations are missing, sensitivity bounds show how the unknown outcomes could affect the ranking.

[Datasets](#datasets) · [Findings](#what-coverage-changes) · [Related benchmarks](#related-benchmarks) · [Quick start](#quick-start) · [Reproduce the evaluation](#reproduce-the-registered-evaluation) · [Release archives](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md)

![Three observed data streams showing an SDO/AIA 193 Å solar image, the May 2024 Kyoto Dst storm profile, and September 2025 radial solar-wind speeds from Solar Orbiter and Parker Solar Probe.](docs/assets/benchmark-observations.png)

*Examples of real observations. The panels use separate historical periods. Gaps in the spacecraft traces are missing or filtered measurements.* [Figure sources and credits](docs/assets/benchmark-observations.md)

## Datasets

### Continuous core tasks

| Task | Data type | Data sources | Forecast target | Lead | Eligible | Observed | Test groups |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| **Wind \|B\|** | Image + time series | Wind MFI/SWE (NASA SPDF) · SDO AIA/HMI (optional) | Near-Earth solar-wind magnetic-field magnitude (nT) | 72 h | 491 | 491 | 4 year folds |
| **Dst** | Image + time series | NASA OMNI2 / WDC Kyoto · SDO AIA/HMI (optional) | Geomagnetic Dst (nT) | 24 h | 8,055 | 8,055 | 3 year folds |
| **Cross-spacecraft wind speed**<br>PSP → Solar Orbiter | Time series | PSP and Solar Orbiter (NASA COHOWeb) · JPL Horizons | Solar Orbiter radial proton speed (km/s) | 24 h | 443 | 381 | 6 orbits |
| **Cross-spacecraft wind speed**<br>Solar Orbiter → PSP | Time series | PSP and Solar Orbiter (NASA COHOWeb) · JPL Horizons | PSP radial proton speed (km/s) | 24 h | 268 | 224 | 11 orbits |

Observed counts issues with a verifying measurement. The table shows the public Dst roster. The full historical Dst roster has 10,066 eligible issues. The arrows indicate transfer from the training spacecraft to the test spacecraft.

### Separately scored event extensions

| Extension | Data type | Data sources | Forecast target | Evaluation counts |
| --- | --- | --- | --- | --- |
| **SEP** | Time series + event labels | GOES (NASA CLEAR-SRAG) · NOAA RSGA | Next-day proton-event onset | 830 labeled days · 616 eligible · 21 strict onsets |
| **CME** | Event records | NASA CCMC DONKI / WSA–ENLIL · in situ shock records | Near-Earth shock arrival | 58 shocks · 39 timing pairs · 16 qualifying updates |

SEP requires 72 quiet hours. CME includes confirmed single-source shocks. [Dataset sources and credits](SOURCES.md)

**Registered release IDs.** The v1.1.0 kit uses `c1`, `c2`, `c5-solo`, and `c5-psp` in replay paths and score files. The spacecraft task is labeled `C5` in older documents. The scorer also accepts the earlier `c3-solo` and `c3-psp` aliases. The companion archives use `C3` for SEP and `C4` for CME.

## Quick start

Use Python 3.11 in a fresh virtual environment. This example downloads the pinned benchmark kit, generates Solar Orbiter forecasts from public data, and scores both a full and a partial submission.

```sh
python reproduce/fetch_release.py core
python -m pip install -r examples/c5-solo/requirements.txt
python -B examples/c5-solo/onboard.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --run .replay/solar-orbiter-run
```

The run writes `score.json` and `score-complete-history.json` to `.replay/solar-orbiter-run/`. It pairs 381 issues when using all registered inputs and 304 when requiring complete input windows. [Solar Orbiter forecast example](examples/c5-solo/README.md)

To score your own forecast, use the registered times in [`benchmark/origins/`](benchmark/origins/) and a CSV with `issue_utc,target_utc,prediction`. After running the example, score a new submission on the same Solar Orbiter task as follows. Add `--partial` if you issue on a subset of eligible cases.

```sh
python -B benchmark/score.py --kit .replay/solar-orbiter-run/kit --task psp-to-solo --run .replay/solar-orbiter-run --csv my-forecasts.csv --out .replay/my-score.json
```

## Reproduce the registered evaluation

The public Windows x64 workflow rebuilds the registered scalar references and the 26 paired comparisons. Replace `PY39` and `PY311` with the paths of your Python 3.9 and 3.11 executables. The runner creates isolated environments and needs network access to retrieve the pinned dependencies and observations.

```sh
PY311 -B reproduce/fetch_release.py core
PY39 -B reproduce/public_reproduce.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --python39 PY39 --python311 PY311 --work .replay/run
```

The scores are saved to `.replay/run/replay/main.csv`. [Replay guide](reproduce/README.md) · [Submission contract](benchmark/README.md) · [Artifact registry](ARTIFACTS.json)

## What coverage changes

- **Wind |B|, missing forecasts.** The frozen Surya readout appeared to lower RMSE by **13.6%** when compared with a Wind-only reference scored over all 491 issues. On the 346 shared issues, its RMSE was **0.054 nT higher**, with a paired interval spanning zero. The reference's own RMSE fell from 4.671 to 3.984 nT on those dates. [Coverage audit](experiments/c1-spatial-control/coverage/README.md)
- **Dst, a fixed fallback.** Using the Surya readout where it issued and the scalar tree on the remaining issues increased RMSE by **0.387 nT** compared with using the tree on all 8,055 issues. [Fallback results](experiments/scalar-fallback/README.md)
- **Cross-spacecraft wind speed, missing verifying observations.** Both methods have forecasts for all 711 eligible issues. Only 605 have verifying speeds. A source-trained autoregression beat Chronos-2 on those measured cases in both transfer directions. The ranking extends to all issues if the missing speeds lie within the source-training ranges. Under the wider registered bounds of 125 to 1,000 km/s, either method could rank first. [Missing-observation analysis](experiments/c5-missing-truth/README.md)

## Related benchmarks

- **SuryaBench** provides standardized SDO imagery and task datasets. Its solar-wind experiments evaluate near-Earth background wind speed. Wind |B| evaluates the magnetic-field magnitude measured by Wind. Cross-spacecraft wind speed uses local radial speed at Parker Solar Probe and Solar Orbiter and tests transfer on held-out orbits. [SuryaBench paper](https://www.nature.com/articles/s41597-026-06552-5) · [Cross-spacecraft historical protocol](benchmark/c5/README.md)
- **NOAA MagNet** evaluates Dst at the current hour and one hour ahead using real-time solar-wind input streams. SpaceWx-Bench's core Dst task uses a 24-hour lead in a historical replay. The separate MagNet +1 h check applies the coverage protocol to the official test archive. The strict-input method's RMSE difference moved from **1.149 nT lower** with a full-roster reference to **0.377 nT higher** on the 20,526 shared issues, with a paired interval spanning zero. [MagNet competition](https://www.drivendata.org/competitions/73/noaa-magnetic-forecasting/) · [Replay protocol and results](experiments/magnet/README.md)
- **CLEAR-SRAG and NASA CCMC.** CLEAR-SRAG publishes historical GOES proton-event data. The Earth CME Scoreboard collects forecasts before CME arrival for subsequent validation. The SEP and CME extensions use fixed historical cohorts to score next-day proton onsets and the timing of confirmed shocks, respectively. [CLEAR-SRAG SEP dataset](https://ccmc.gsfc.nasa.gov/swxcoe/clear/benchmark.php) · [Earth CME Scoreboard](https://ccmc.gsfc.nasa.gov/scoreboards/cme/earth/)

## Repository guide

| Directory | Start here for |
| --- | --- |
| [`benchmark/`](benchmark/) | Scoring code, task setup, registered issues and submission contract |
| [`reproduce/`](reproduce/) | Checksum-verified downloads and public replay |
| [`examples/`](examples/) | A complete forecast submission from public observations |
| [`experiments/`](experiments/) | Coverage masks, fallback, spatial controls, missing verification and the MagNet replay |

The [full-materials branch](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md) holds registered archives and their supporting material. The [v1.1.0 release](https://github.com/ZubinZhou/SpaceWx-Bench/tree/v1.1.0) remains available for exact replay. Released packages are pinned by commit and SHA-256 in [`ARTIFACTS.json`](ARTIFACTS.json).

## Citation and data terms

Project code is MIT licensed. Cite the benchmark and the providers whose observations or checkpoints you use. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
