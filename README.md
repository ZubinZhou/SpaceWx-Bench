# SpaceWx-Bench

**A benchmark for space weather forecasts under unequal coverage.**

The three core datasets cover near-Earth solar-wind magnetic-field magnitude (D1), the geomagnetic disturbance storm time index (D2), and transfer of local radial solar-wind speed forecasts between Parker Solar Probe (PSP) and Solar Orbiter (D3). Two separately scored event extensions cover next-day solar energetic particle (SEP) onsets and near-Earth shock arrival associated with coronal mass ejections (CME).

A forecast can be missing, or it can exist while the verifying observation is missing. The benchmark records both kinds of coverage on a fixed list of eligible forecast times and compares methods on the same issue and target times. When every eligible issue has an observation, a fixed fallback lets us score the whole list even if a model skips some issues. Where observations are missing, sensitivity bounds show how the unknown outcomes could affect the ranking.

[Datasets](#datasets) · [Findings](#what-coverage-changes) · [Related benchmarks](#related-benchmarks) · [Quick start](#quick-start) · [Reproduce the evaluation](#reproduce-the-registered-evaluation) · [Release archives](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md)

![Three observed data streams showing an SDO/AIA 193 Å solar image, the May 2024 Kyoto Dst storm profile, and September 2025 radial solar-wind speeds from Solar Orbiter and Parker Solar Probe.](docs/assets/benchmark-observations.png)

*Examples of real observations. The panels use separate historical periods. Gaps in the spacecraft traces are missing or filtered measurements.* [Figure sources and credits](docs/assets/benchmark-observations.md)

## Datasets

### Continuous core datasets

| ID | Application | Broader topic | Data type | Data sources | Forecast target | Lead | Evaluation cohort |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| **D1** | Solar Wind Magnetic Field Forecasting | Near-Earth solar wind | Image + time series | Wind MFI/SWE (NASA SPDF) · SDO AIA/HMI (optional) | Near-Earth solar-wind magnetic-field magnitude (nT) | 72 h | 491/491 · 4 year folds |
| **D2** | Geomagnetic Index Forecasting | Geomagnetic storms | Image + time series | NASA OMNI2 / WDC Kyoto · SDO AIA/HMI (optional) | Geomagnetic Dst (nT) | 24 h | 8,055/8,055 · 3 year folds |
| **D3** | Cross-Spacecraft Wind Forecasting | Inner heliosphere | Time series | PSP and Solar Orbiter (NASA COHOWeb) · JPL Horizons | Radial proton speed at the test spacecraft (km/s) | 24 h | Parker Solar Probe → Solar Orbiter · 443/381 · 6 orbits<br>Solar Orbiter → Parker Solar Probe · 268/224 · 11 orbits |

Counts are shown as eligible / observed issues. Observed issues have a verifying measurement. The table shows the public D2 roster. Its full historical roster has 10,066 eligible issues. D3 directions run from the training spacecraft to the test spacecraft.

### Separately scored event extensions

| Extension | Data type | Data sources | Forecast target | Evaluation counts |
| --- | --- | --- | --- | --- |
| **SEP** | Time series + event labels | GOES (NASA CLEAR-SRAG) · NOAA RSGA | Next-day proton-event onset | 830 labeled days · 616 eligible · 21 strict onsets |
| **CME** | Event records | NASA CCMC DONKI / WSA–ENLIL · in situ shock records | Near-Earth shock arrival | 58 shocks · 39 timing pairs · 16 qualifying updates |

SEP requires 72 quiet hours. CME includes confirmed single-source shocks. [Dataset sources and credits](SOURCES.md)

**Registered release IDs.** In v1.1.0 paths and score files, D1 maps to `c1`, D2 to `c2`, and D3 to `c5-solo` (PSP → Solar Orbiter) or `c5-psp` (Solar Orbiter → PSP). Older documents refer to D3 as `C5`. The scorer also accepts `c3-solo` and `c3-psp`. The SEP and CME companion archives use `C3` and `C4`, respectively.

## Quick start

Use Python 3.11 in a fresh virtual environment. This example downloads the pinned benchmark kit, generates Solar Orbiter forecasts from public data, and scores both a full and a partial submission.

```sh
python reproduce/fetch_release.py core
python -m pip install -r examples/c5-solo/requirements.txt
python -B examples/c5-solo/onboard.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --run .replay/solar-orbiter-run
```

The run writes `score.json` and `score-complete-history.json` to `.replay/solar-orbiter-run/`. It pairs 381 issues when using all registered inputs and 304 when requiring complete input windows. [Solar Orbiter forecast example](examples/c5-solo/README.md)

To score your own forecast, use the registered times in [`benchmark/origins/`](benchmark/origins/) and a CSV with `issue_utc,target_utc,prediction`. After running the example, score a new D3 submission for Solar Orbiter as follows. Add `--partial` if you issue on a subset of eligible cases.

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

- **D1, missing forecasts.** The frozen Surya readout appeared to lower RMSE by **13.6%** when compared with a Wind-only reference scored over all 491 issues. On the 346 shared issues, its RMSE was **0.054 nT higher**, with a paired interval spanning zero. The reference's own RMSE fell from 4.671 to 3.984 nT on those dates. [Coverage audit](experiments/c1-spatial-control/coverage/README.md)
- **D2, a fixed fallback.** Using the Surya readout where it issued and the scalar tree on the remaining issues increased RMSE by **0.387 nT** compared with using the tree on all 8,055 issues. [Fallback results](experiments/scalar-fallback/README.md)
- **D3, missing verifying observations.** At the registered 24-hour lead, both methods have forecasts for all 711 eligible issues. Only 605 have verifying speeds. A source-trained autoregression beat Chronos-2 on those measured cases in both transfer directions. The ranking extends to all issues if the missing speeds lie within the source-training ranges. Under the wider registered bounds of 125 to 1,000 km/s, either method could rank first. [Missing-observation analysis](experiments/c5-missing-truth/README.md)

### Research follow-up

- **Operational Ap forecasts.** An independent 2010–2022 replay compares Australian ASWFC and NOAA daily Ap forecasts against definitive GFZ observations. At midnight the comparisons favor ASWFC under all three scoring rules. At 23:45 UTC the apparent advantage of **0.687 Ap units** falls to **0.203** on common days and **0.163** with fixed fallback, with both adjusted intervals spanning zero. Equal-count omission controls quantify how the retained dates affected the reference error.
- **D3 across lead times.** Sharing one unknown value among forecasts of the same spacecraft and target hour narrows the 24/48/72 h joint error-difference bounds by **14.3%** on the original PSP cohort, **15.5%** on Solar Orbiter, and **7.7%** on the two additional PSP orbits. All three bounds still include zero under the registered quality-control range.
- **Surya image age.** On matched 2023–2024 issues, the same frozen Surya pipeline compared images observed within 72 hours before issue with registered 21–35-day images. The old-minus-recent RMSE difference was **−0.065 nT** on D1 (39/308 issues) and **−1.022 nT** on D2 (585/5,335 issues). Both paired 95% intervals span zero. [Historical replay and version-clock audit](https://github.com/ZubinZhou/SpaceWx-Bench/tree/00d97c598dfee7479df773b9bdcbd0ba9ad22725/companions/surya-image-age)

[Research draft, Overleaf source and offline score replays](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ab5c51613697aa0900ef33b42e2c4ef739dcb74a/companions/coverage-followup)

## Related benchmarks

- **SuryaBench** provides standardized SDO imagery and task datasets. Its solar-wind experiments evaluate near-Earth background wind speed. D1 evaluates the magnetic-field magnitude measured by Wind. D3 uses local radial speed at Parker Solar Probe and Solar Orbiter and tests transfer on held-out orbits. [SuryaBench paper](https://www.nature.com/articles/s41597-026-06552-5) · [Cross-spacecraft historical protocol](benchmark/c5/README.md)
- **NOAA MagNet** evaluates Dst at the current hour and one hour ahead using real-time solar-wind input streams. D2 uses a 24-hour lead in a historical replay. The separate MagNet +1 h check applies the coverage protocol to the official test archive. The strict-input method's RMSE difference moved from **1.149 nT lower** with a full-roster reference to **0.377 nT higher** on the 20,526 shared issues, with a paired interval spanning zero. [MagNet competition](https://www.drivendata.org/competitions/73/noaa-magnetic-forecasting/) · [Replay protocol and results](experiments/magnet/README.md)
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
