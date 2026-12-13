# SpaceWx-Bench

**SpaceWx-Bench: Evaluating Space Weather Forecasts under Unequal Coverage**

[Rebuild all three datasets](reproduce/CALENDAR.md) · [Submit forecasts](reproduce/CALENDAR.md#submit-a-forecast) · [Research draft and Overleaf ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/coverage-robustness/paper) · [Scores and checks](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/coverage-robustness)

A complete-input test set can discard a forecast time before a model has a chance to predict it. A model can also skip a time, or issue a forecast that cannot be verified. SpaceWx-Bench registers the schedule first and records each of those outcomes separately.

The three core datasets cover near-Earth solar-wind magnetic-field magnitude (D1), the geomagnetic disturbance storm time index (D2), and transfer of local radial solar-wind speed forecasts between Parker Solar Probe (PSP) and Solar Orbiter (D3). Two separately scored event extensions cover next-day solar energetic particle (SEP) onsets and near-Earth shock arrival associated with coronal mass ejections (CME).

[Datasets](#datasets) · [Model comparisons](#when-does-a-ranking-survive-a-change-of-fallback) · [Issuance rules](#what-changes-on-the-full-schedule) · [Related benchmarks](#related-benchmarks) · [Quick start](#quick-start) · [Original evaluation](#reproduce-the-registered-evaluation) · [Release archives](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md)

![Three observed data streams showing an SDO/AIA 193 Å solar image, the May 2024 Kyoto Dst storm profile, and September 2025 radial solar-wind speeds from Solar Orbiter and Parker Solar Probe.](docs/assets/benchmark-observations.png)

*Examples of real observations. The panels use separate historical periods. Gaps in the spacecraft traces are missing or filtered measurements.* [Figure sources and credits](docs/assets/benchmark-observations.md)

## Datasets

### Continuous core datasets

| ID | Application | Broader topic | Data type | Data sources | Forecast target | Lead | Evaluation cohort |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| **D1** | Solar Wind Magnetic Field Forecasting | Near-Earth solar wind | Image + time series | Wind MFI/SWE (NASA SPDF) · SDO AIA/HMI (optional) | Near-Earth solar-wind magnetic-field magnitude (nT) | 72 h | 692/671 · 4 year folds |
| **D2** | Geomagnetic Index Forecasting | Geomagnetic storms | Image + time series | NASA OMNI2 / WDC Kyoto · SDO AIA/HMI (optional) | Geomagnetic Dst (nT) | 24 h | 8,760/8,760 · 3 year folds |
| **D3** | Cross-Spacecraft Wind Forecasting | Inner heliosphere | Time series | PSP and Solar Orbiter (NASA COHOWeb) · JPL Horizons | Radial proton speed at the test spacecraft (km/s) | 24 h | Parker Solar Probe → Solar Orbiter · 522/419 · 6 orbits<br>Solar Orbiter → Parker Solar Probe · 818/349 · 11 orbits |

Counts show scheduled / verified issues on the new [D1 and D3 calendars](benchmark/issue_grid/README.md) and [D2 calendar](benchmark/dst_grid/README.md). D3 directions run from training to test spacecraft. The original v1.1.0 public replay retains D1 491/491, D2 8,055/8,055 and D3 443/381 and 268/224. The older D2 historical count of 10,066 includes dates outside its public replay.

### Separately scored event extensions

| Extension | Data type | Data sources | Forecast target | Evaluation counts |
| --- | --- | --- | --- | --- |
| **SEP** | Time series + event labels | GOES (NASA CLEAR-SRAG) · NOAA RSGA | Next-day proton-event onset | 830 labeled days · 616 eligible · 21 strict onsets |
| **CME** | Event records | NASA CCMC DONKI / WSA–ENLIL · in situ shock records | Near-Earth shock arrival | 58 shocks · 39 timing pairs · 16 qualifying updates |

SEP requires 72 quiet hours. CME includes confirmed single-source shocks. [Dataset sources and credits](SOURCES.md)

**Registered release IDs.** In v1.1.0 paths and score files, D1 maps to `c1`, D2 to `c2`, and D3 to `c5-solo` (PSP → Solar Orbiter) or `c5-psp` (Solar Orbiter → PSP). Older documents refer to D3 as `C5`. The scorer also accepts `c3-solo` and `c3-psp`. The SEP and CME companion archives use `C3` and `C4`, respectively.

## When does a ranking survive a change of fallback?

A fallback is the forecast used when a model cannot issue one. Compare both models on common measured dates, then apply the same fallback to both on **all measured dates**. Changes in the gap below reflect a change of evaluation set and service, with both forecast files held fixed.

| Model A vs B | Shared measured | Shared RMSE gap | With default fallback | With an alternative |
| --- | ---: | ---: | ---: | ---: |
| D1 strict multichannel vs field-only Ridge | 491 | −0.012 nT | +0.324 nT | −0.018 nT |
| D2 strict tree vs Dst-only Ridge | 8,055 | −1.196 nT | −0.485 nT | — |
| D3 strict AR vs trailing median, Solar Orbiter | 375 | −13.19 km/s | −9.90 km/s | −10.93 km/s |
| D3 strict AR vs trailing median, PSP | 223 | −12.95 km/s | −8.85 km/s | −9.14 km/s |

A negative difference favors A. D1 uses persistence with training mean backup, then the training mean alone. D2 uses persistence. Its 95% interval widens across zero on the measured calendar [−0.971, +0.047] nT. D3 uses 400 km/s, then the last available scheduled speed if present and 400 otherwise. Both D3 **model** rankings remain unresolved when unmeasured speeds may take any value in 125–1,000 km/s.

A separate **issuance** comparison holds the fitted model fixed. On Solar Orbiter, allowing shorter histories wins for every allowed completion under 400 km/s and loses for every completion under the last-speed rule. Only 15 extra measured cases drive the measured difference. On five previously unused Helios 1 target orbits, changing the rule resolves an uncertain ranking without reversing the measured winner. On D2, a trained Dst-only fallback reduces the native tree's advantage over strict issuance from 0.694 to 0.160 nT.

![How changing the weight of the last speed changes bounds on the full-calendar MSE gap between relaxed and strict autoregression.](docs/assets/fallback.png)

The Solar Orbiter sweep is exploratory. The shaded ranges cover possible missing values on these fixed dates. They are separate from uncertainty due to sampling other orbits. [Run the comparisons and submit your own fallback](experiments/coverage-robustness/README.md) · [Build a new forecast from eligible inputs](examples/calendar-external/README.md) · [Helios design](experiments/coverage-robustness/external/README.md)

## What changes on the full schedule?

In each row, both strategies use the same fitted model and make **identical forecasts on every shared issue**. The strict strategy skips incomplete histories. The expanded strategy uses partial histories when possible. Both use the same fallback whenever they abstain. The last three columns use all **measured** targets and a paired 95% interval. Negative differences favor expanded issuance.

| Target | Common measured | Newly served and measured | Expanded RMSE | Strict RMSE | Difference [95% interval] |
| --- | ---: | ---: | ---: | ---: | ---: |
| D1 Wind | 491 | 180 | 4.363 | 4.702 | −0.340 [−0.552, −0.176] nT |
| D2 Dst | 8,055 | 705 | 21.941 | 22.635 | −0.694 [−1.148, −0.271] nT |
| D3 Solar Orbiter | 381 | 15 | 98.93 | 100.07 | −1.14 [−3.15, +0.29] km/s |
| D3 PSP | 224 | 37 | 85.00 | 86.50 | −1.50 [−2.87, −0.18] km/s |

![Input selection and missing targets across all four schedules. For Solar Orbiter only the measured interval spans zero. For PSP only the full-calendar bounds span zero.](docs/assets/calendar.png)

- **D1 depends on the fallback.** Filling missing test inputs with training means helps against persistence. A field-only Ridge fallback reduces the difference to −0.007 nT [−0.083, +0.047]. Even the annual training target mean alone scores 4.303 nT. [D1 and D3 protocol](benchmark/issue_grid/README.md)
- **D2 separates selection from performance.** Persistence error is 14.11 nT higher on 705 excluded cases than on retained cases. Removing the May 2024 storm changes that gap to −1.97 nT. Both intervals span zero. The tree's native missing-value routing still beats abstention with persistence by 0.52 nT after removing that episode. All eight recovered targets at Dst ≤ −200 nT belong to that one storm. [D2 protocol](benchmark/dst_grid/README.md)
- **D3 separates sampling from missing observations.** Both autoregressions fall back to 400 km/s. Only one missing target on Solar Orbiter and 51 on PSP have different forecasts. Under a shared speed of 125–1,000 km/s per missing hour the full-calendar ordering favors relaxed issuance on Solar Orbiter and remains unresolved on PSP. Measured RMSE intervals resample whole orbits. The bounds describe possible MSE differences on the fixed calendar.

The new measured forecasts account for 26.83%, 8.05%, 3.78% and 10.08% of total score weight respectively. They explain the full measured squared-error difference in each pair. D3 weights orbits equally. We keep targets, units and directions separate. [Reproduce the accounting](experiments/calendar-selection/README.md) · [Figure source](experiments/calendar-selection/figure/README.md) · [Results](https://github.com/ZubinZhou/SpaceWx-Bench/tree/6c7dca3d7740bd6742389d802dc3e82e63227a9d/companions/unified-calendar/selection)

## Quick start

Use separate Python 3.9 and 3.11 environments. Replace `PY39` and `PY311` with their executable paths. The [calendar guide](reproduce/CALENDAR.md) includes pinned inputs, offline options and examples for third-party models.

```sh
PY39 -m pip install -r benchmark/r2/requirements-c1.txt
PY311 -m pip install -r benchmark/r2/requirements-c2.txt -r benchmark/c5/core/requirements.txt
PY311 -B reproduce/run_calendar.py replay --python-d1 PY39 --run .replay/calendar
PY311 -B reproduce/check_calendar.py --run .replay/calendar --out .replay/calendar-check.json
```

Inspect `.replay/calendar/summary.csv` for the four primary comparisons and the D1 fallback check. For a new forecast, use a [calendar template](benchmark/origins/) ending in `-grid.csv` and the fields `issue_utc,target_utc,prediction`. The following example scores the reconstructed strict tree as a partial submission, then compares the two D2 forecast files.

```sh
PY311 -B reproduce/run_calendar.py score --run .replay/calendar --task dst-grid --csv .replay/calendar/dst-grid/examples/strict_tree.csv --partial --out .replay/strict.json
PY311 -B reproduce/run_calendar.py compare --run .replay/calendar --task dst-grid --a .replay/calendar/dst-grid/examples/native_tree.csv --b .replay/calendar/dst-grid/examples/strict_tree.csv --out .replay/paired.json
```

This historical evaluation uses archived versions frozen at 2026-12-12 15:28:13 UTC. The availability clocks are replay assumptions. Public observations and labels do not establish real-time receipt or a blind test.

### Original v1.1.0 example

Use Python 3.11 in a fresh virtual environment. This example downloads the pinned benchmark kit, generates Solar Orbiter forecasts from public data, and scores both a full and a partial submission.

```sh
python reproduce/fetch_release.py core
python -m pip install -r examples/c5-solo/requirements.txt
python -B examples/c5-solo/onboard.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --run .replay/solar-orbiter-run
```

The run writes `score.json` and `score-complete-history.json` to `.replay/solar-orbiter-run/`. It pairs 381 issues when using all registered inputs and 304 when requiring complete input windows. [Solar Orbiter forecast example](examples/c5-solo/README.md)

For the original tasks, use the registered times in [`benchmark/origins/`](benchmark/origins/) and a CSV with `issue_utc,target_utc,prediction`. After running the example, score a new D3 submission for Solar Orbiter as follows. Add `--partial` if you issue on a subset of eligible cases.

```sh
python -B benchmark/score.py --kit .replay/solar-orbiter-run/kit --task psp-to-solo --run .replay/solar-orbiter-run --csv my-forecasts.csv --out .replay/my-score.json
```

### Compare two submissions

Use two CSVs to report issuance, known targets, shared scores and a fixed reference fallback. D3 also reports how unknown observations affect the ranking at 24 h or jointly at 24, 48 and 72 h. After the original v1.1.0 example, run the following example with two partial submissions.

```sh
python -B benchmark/compare.py --kit .replay/solar-orbiter-run/kit --run .replay/solar-orbiter-run --task psp-to-solo --a examples/compare-d3/a.csv --b examples/compare-d3/b.csv --fallback registered-reference --out .replay/d3-comparison.json
```

Both methods issue on four cases, two of which have verifying observations. The fallback comparison covers all 381 observed cases. [Submission contract](benchmark/README.md#compare-two-models) · [Single- and multi-lead examples](examples/compare-d3/README.md)

## Reproduce the registered evaluation

The public Windows x64 workflow rebuilds the registered scalar references and the 26 original score rows. Replace `PY39` and `PY311` with the paths of your Python 3.9 and 3.11 executables. The runner creates isolated environments and needs network access to retrieve the pinned dependencies and observations.

```sh
PY311 -B reproduce/fetch_release.py core
PY39 -B reproduce/public_reproduce.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --python39 PY39 --python311 PY311 --work .replay/run
```

The scores are saved to `.replay/run/replay/main.csv`. [Replay guide](reproduce/README.md) · [Submission contract](benchmark/README.md) · [Artifact registry](ARTIFACTS.json)

## What coverage changes

These results refer to the original v1.1.0 rosters. For a direct link to the expanded calendars, [replay four archived submissions](experiments/archive-transfer/README.md). Holding the fallback fixed, the Chronos-2 minus AR difference on measured PSP dates decreases from +11.45 to +7.08 km/s. Neither side was attempted on the additional dates. The change reflects weights and denominators. [All four comparisons](https://github.com/ZubinZhou/SpaceWx-Bench/tree/6c7dca3d7740bd6742389d802dc3e82e63227a9d/companions/unified-calendar/archive-transfer)

- **D1, missing forecasts.** The frozen Surya readout appeared to lower RMSE by **13.6%** when compared with a Wind-only reference scored over all 491 issues. On the 346 shared issues, its RMSE was **0.054 nT higher**, with a paired interval spanning zero. The reference's own RMSE fell from 4.671 to 3.984 nT on those dates. [Coverage audit](experiments/c1-spatial-control/coverage/README.md)
- **D2, original v1.1.0 tree fallback.** Using the Surya readout where it issued and the scalar tree on the remaining issues increased RMSE by **0.387 nT** compared with using the tree on all 8,055 issues. [Fallback results](experiments/scalar-fallback/README.md)
- **D3, missing verifying observations.** At the registered 24-hour lead, both methods have forecasts for all 711 eligible issues. Only 605 have verifying speeds. A source-trained autoregression beat Chronos-2 on those measured cases in both transfer directions. The ranking extends to all issues if the missing speeds lie within the source-training ranges. Under the wider registered bounds of 125 to 1,000 km/s, either method could rank first. [Missing-observation analysis](experiments/c5-missing-truth/README.md)

### Research follow-up

- **Ap product sensitivity.** With a 23:45 UTC cutoff, pairing reduces Australia's apparent RMSE advantage from **0.687 to 0.203 Ap** in the original replay. On 2,397 matched dates the midnight fallback difference (ASWFC minus NOAA) changes from **−0.402** with RSGA to **−0.111 Ap** with daypre. Only the second interval includes zero. [Product audit and replay](https://github.com/ZubinZhou/SpaceWx-Bench/tree/cdc32c43a5fa4e074556f2bb9b5dee3d3b72aaaf/companions/verification-followup/ap)
- **D3 missing observations.** With 10% of measured hours hidden on the original PSP sample, using one verifying speed per spacecraft hour across three leads raises the share of masks with a definite ranking from **83.3–91.1% to 97.2–99.6%**. On six independent Helios 2 orbits, the primary mask gives **20.62%** narrower bounds and the close comparison remains unresolved in all 6,000 trials. [Masking and recovery](https://github.com/ZubinZhou/SpaceWx-Bench/tree/cdc32c43a5fa4e074556f2bb9b5dee3d3b72aaaf/companions/verification-followup/d3) · [Original bounds](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ab5c51613697aa0900ef33b42e2c4ef739dcb74a/companions/coverage-followup/d3)
- **Surya image age.** On matched 2023–2024 issues, the same frozen Surya pipeline compared images observed within 72 hours before issue with registered 21–35-day images. The old-minus-recent RMSE difference was **−0.065 nT** on D1 (39/308 issues) and **−1.022 nT** on D2 (585/5,335 issues). Both paired 95% intervals span zero. [Historical replay and version-clock audit](https://github.com/ZubinZhou/SpaceWx-Bench/tree/00d97c598dfee7479df773b9bdcbd0ba9ad22725/companions/surya-image-age) The D2 image-age panel covers 0 of 58 issues with verifying Dst ≤ −100 nT. A separate outcome-selected analysis covers all 58 issues in 16 episodes. Old minus recent RMSE was +0.87 nT [−7.00, +6.62]. [Storm forecasts and rescoring](https://github.com/ZubinZhou/SpaceWx-Bench/tree/6c7dca3d7740bd6742389d802dc3e82e63227a9d/companions/unified-calendar/storm) · [Earlier six-case analysis](https://github.com/ZubinZhou/SpaceWx-Bench/tree/cdc32c43a5fa4e074556f2bb9b5dee3d3b72aaaf/companions/verification-followup/storm)

[Earlier draft and reproduction guides](https://github.com/ZubinZhou/SpaceWx-Bench/tree/cdc32c43a5fa4e074556f2bb9b5dee3d3b72aaaf/companions/verification-followup)

## Related benchmarks

Solar flare comparisons already use common samples and explicit treatments for missed forecasts. SpaceWx-Bench measures how selection changes reference error and bounds paired loss when several forecasts share an unobserved outcome. [Barnes et al. (2016)](https://doi.org/10.3847/0004-637X/829/2/89) · [Leka et al. (2019)](https://doi.org/10.3847/1538-4365/ab2e12)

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

Project code is MIT licensed. Record the exact source commit, calendar or original roster, and fallback used. Cite the benchmark and the providers whose observations or checkpoints you use. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
