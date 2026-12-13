# SpaceWx-Bench

**SpaceWx-Bench: Evaluating Space Weather Forecasts under Unequal Coverage**

[Try a small example](#quick-start) · [Train a model](examples/fit/README.md) · [Evaluate your forecasts](reproduce/CALENDAR.md) · [Reproduce the results](reproduce/VERIFY.md) · [Public tables](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/outputs) · [Paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/time-transfer/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/time-transfer/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip)

Can a model look more accurate simply by skipping difficult dates? **SpaceWx-Bench** records when a forecast is due, which inputs are available, whether a forecast was issued and whether the target was measured. It evaluates three continuous forecast datasets and two event extensions.

On the original Wind test set, Surya plus scalar inputs appeared to improve RMSE by **13.6%**. On the 346 dates both methods covered, its RMSE was **4.038 nT** against **3.984 nT** for the scalar model alone. The matched interval includes zero. [Read the comparisons](docs/RESULTS.md)

![Three observed data streams showing an SDO/AIA 193 Å solar image, the May 2024 Kyoto Dst storm profile, and September 2025 radial solar-wind speeds from Solar Orbiter and Parker Solar Probe.](docs/assets/benchmark-observations.png)

*Examples of real observations. The panels use separate historical periods. Gaps in the spacecraft traces are missing or filtered measurements.* [Figure sources and credits](docs/assets/benchmark-observations.md)

## Quick start

From the repository root, print issue counts and splits using Python 3.11 and the standard library. This checks the four submission templates without downloading data.

```sh
python -B reproduce/dataset_catalog.py
```

**Try a missing observation.** With NumPy and SciPy installed, the following examples need no data download.

```sh
python -B benchmark/joint_bounds.py examples/shared-verification/example.csv --limits 125 1000
python -B examples/shared-verification/one_reading.py
```

In the first example B can win under either backup in isolation, but the same missing speed cannot make B win twice. In the second, the largest forecast disagreement occurs at a time when no possible observation can decide the contest. [Examples and interpretation](examples/shared-verification/README.md)

[Check the ranking calculations offline](reproduce/CALENDAR.md#verify-joint-rankings-offline) with `python -B reproduce/check_geometry.py`. The test compares the numerical solver with exact arithmetic in 384 synthetic cases.

| To do this | Start here |
|---|---|
| Inspect variables, sample counts, splits and time conventions | [Data guide](docs/DATA.md) · [JSON catalog](benchmark/datasets.json) |
| Fit your own predictor on one dataset | [One-dataset replay](reproduce/CALENDAR.md#run-one-dataset) · [Example with nine splits](examples/fit/README.md) |
| Evaluate forecasts without using our training code | [New submission from inputs](examples/calendar-external/README.md) · [Scoring guide](reproduce/CALENDAR.md#submit-a-forecast) |
| Check comparisons without shared issues | [Disjoint submissions on all four directions](reproduce/CALENDAR.md#when-submissions-never-overlap) |
| Compare backup policies or possible rankings | [Compare entries](reproduce/CALENDAR.md#compare-two-fallbacks-or-several-entries) · [Which verification to recover](reproduce/CALENDAR.md#prioritize-missing-verifications) |

Submit `issue_utc,target_utc,prediction` as a CSV. Omit a row to abstain. The evaluator keeps the full schedule. Do not feed test labels or future availability to a predictor.

## Datasets

### Continuous core datasets

| ID | Application | Topic | Data type and source | Target | Lead | Scheduled / verified · test split |
|---|---|---|---|---|---:|---|
| **D1** | Magnetic field forecasting | Near-Earth solar wind | Wind time series, optional SDO images | Field magnitude (nT) | 72 h | 692 / 671 · 4 yearly folds |
| **D2** | Dst forecasting | Geomagnetic disturbance | OMNI2 time series, optional SDO images | Kyoto Dst (nT) | 24 h | 8,760 / 8,760 · 3 yearly folds |
| **D3** | Wind speed transfer | Inner heliosphere | Spacecraft time series and orbits | Local radial speed (km/s) | 24 h | PSP → Solar Orbiter · 522 / 419 · 6 orbits<br>Solar Orbiter → PSP · 818 / 349 · 11 orbits |

The arrow points from the training mission to the test mission. PSP denotes Parker Solar Probe. Lead is the time from forecast issuance to the start of the target hour. It differs from the spacing between forecasts. The [calendar definitions](docs/DATA.md) specify each input window and schedule.

### Separately scored event extensions

| Extension | Data type | Data sources | Forecast target | Evaluation counts |
| --- | --- | --- | --- | --- |
| **SEP** | Time series + event labels | GOES (NASA CLEAR-SRAG) · NOAA RSGA | Next-day proton-event onset | 830 labeled days · 616 eligible · 21 strict onsets |
| **CME** | Event records | NASA CCMC DONKI / WSA–ENLIL · in situ shock records | Near-Earth shock arrival | 58 shocks · 39 timing pairs · 16 qualifying updates |

SEP requires 72 quiet hours. CME includes confirmed single-source shocks. [Dataset sources and credits](SOURCES.md)

## What the evaluation changes

**Direct skill and service performance answer different questions.** Score direct forecasts on shared measured dates. Then specify the backup for missed forecasts and score each complete service on all measured dates. Keep any remaining missing observations explicit.

* **Decisions.** In a 1976–84 Dst replay, scoring every scheduled issue during validation changed 27 of 36 quarterly choices and cut test RMSE by 2.182 nT when gaps were filled with the last Dst value. Letting the same tree route incomplete inputs reduced the change to 6 of 36 choices and the gain to 0.005 nT, with an interval spanning zero. [Backup comparison](experiments/dst-history/decision/backup/README.md)
* **Storms.** On the 2023–25 Dst grid a complete-input filter removed eight of 16 targets at or below −200 nT. All eight were from the same storm. [Input selection](experiments/calendar-selection/README.md) · [Separate image analysis over 210 storm hours](experiments/storm-grid/README.md)
* **Missing observations.** One unknown speed must take the same value across all comparisons. Enforcing this ruled out 81 of 586 otherwise possible pairs of first-place services across 100 related schedules. Yet 77 of the excluded pairs could still come within 1 km/s of first place on both policies. [Joint rankings](experiments/time-transfer/README.md)
* **One additional reading.** Of 443 unresolved simulated D3 outages at midnight, 136 could never be settled with one measurement under the stated bounds. Only 262 could be settled using actual hidden readings. Choosing the target by a simple median rule settled all 262. On real gaps the instrument audit recovered no labels. [Controls](experiments/review-intervals/controls/README.md) · [Archive check](experiments/review-intervals/support/README.md)

![D3 at midnight has 443 unresolved windows, 307 potentially decidable and 262 actually attainable. D2 recoveries settle fewer than four percent of unresolved windows.](docs/assets/review-intervals.png)

See [results and limitations](docs/RESULTS.md) for alternate periods, image age, missing inputs in training, forecast delivery, masking, Ap bulletins and sensitivity to individual storms. Overlapping windows reuse observations. The results describe historical archives. They cannot establish input availability in real time.

## Reproduce the results

Use the [locked Python 3.11 CPU environment](reproduce/VERIFY.md) from a fresh checkout.

```sh
python -B reproduce/replay_paper.py --run .replay/audit
```

This checks 371 input identities, rebuilds the calendars, fits the baselines and verifies 75 tables. Look for `passed` in `.replay/audit/paper-verification.json`. See the [complementary experiments](reproduce/STUDIES.md) for five decision tables, the MagNet refit, instrument audits and rescoring of Ap, image-age and storm results. [Check the manuscript tables](reproduce/TABLES.md) to run the two sensitivity studies, rebuild 66 rows and verify the two event cohorts. [Regenerate all 11 figures](reproduce/FIGURES.md) in a separate plotting environment. Image feature extraction is separate. Both Windows and Linux checks were run by the authors. [Report a reproduction](reproduce/VERIFY.md#report-a-reproduction)

The [original replay](reproduce/README.md#original-v110-release) uses input-filtered rosters and retains the 26 original score rows. Its sample counts differ from the schedules above. [Versioned archives](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md) · [Experiment guide](experiments/README.md)

## Related benchmarks

[SuryaBench](https://www.nature.com/articles/s41597-026-06552-5) provides six heliophysics applications including near-Earth background wind speed. D1 predicts field magnitude. D3 tests transfer of local radial speed across spacecraft. [NOAA MagNet](https://www.drivendata.org/competitions/73/noaa-magnetic-forecasting/) evaluates current- and next-hour Dst. D2 uses a 24-hour lead. Our [MagNet replay](experiments/magnet/README.md) checks unequal coverage on the official test period.

Flare comparisons already use common samples and handle missed forecasts. SpaceWx-Bench also tracks dates excluded before submission, tests decisions in later periods and checks which rankings share a feasible set of missing observations. [Barnes et al.](https://doi.org/10.3847/0004-637X/829/2/89) · [Leka et al.](https://doi.org/10.3847/1538-4365/ab2e12)

## Citation and data terms

Project code is MIT licensed. Record the exact source commit, calendar or original roster, and fallback used. Cite the benchmark and the providers whose observations or checkpoints you use. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
