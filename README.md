# SpaceWx-Bench

**SpaceWx-Bench: Measuring the Value of Forecast Updates**

[Quick start](#quick-start) · [Paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/value/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/value/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Earlier deadline examples](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/updates/SpaceWx-Bench-Deadlines.zip) · [Deadline results](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/updates) · [Evaluation guide](docs/UPDATES.md) · [Reproduction](reproduce/VALUE.md)

[Compare four input sets](reproduce/paired/README.md) · [Complete D2 and D6 study ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/paired/SpaceWx-Bench-Paired.zip) · [Refit the focal tree models](reproduce/COVERAGE.md)

[Reproduce the paired comparisons and delay tests](reproduce/conditional/README.md) · [One offline package](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/conditional/SpaceWx-Bench-Conditional.zip)

[Measure the update given what is already known](experiments/increment/README.md) · [Offline ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/SpaceWx-Bench-Increments.zip) · [Tables and checks](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment)

On 147,800 D2 targets a tree favors new solar wind for entry and Dst for any disturbance in the pooled scores. With complete inputs the latter difference is close to zero. On 1,004 D6 days a 21 h radio prediction helps a history regression but the improved model still loses to the current observation. Run both exploratory comparisons and try your own model with the [paired task](experiments/increment/README.md#supply-your-own-model). The ZIP digest is `e596cb1de71e3d4c1177fbc6e8976f9030fbcdae5619ab406727dcc2662283e7`.

What does the new forecast add if the observation in the same report is already available? At a fixed deadline, a 21-hour solar radio prediction service beats the old daily reading by 3.334 sfu in mean absolute error in 2023–25. It loses by 0.825 sfu to a fresher reading. Both comparisons use the same verification days. Neither the wider simultaneous band nor the January–September 2026 check establishes a stable winner. [Read the study and check the evidence](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/value/paper).

At 03 UTC on 10 May 2024, a model is due to predict tomorrow’s geomagnetic disturbance at the same hour. Two solar wind inputs are missing. Should a forecaster keep yesterday’s prediction, repeat the latest observation or use partial inputs?

On 8,744 aligned Dst targets in 2023–25, an older forecast could replace a missed update 633 times. Reuse lowered service RMSE by 0.496 nT compared with repeating the latest value. It raised RMSE by 0.124 nT compared with letting the current model handle missing inputs. [Calendars and comparisons](docs/UPDATES.md)

SpaceWx-Bench keeps every scheduled decision, the inputs and forecast versions eligible by that deadline, and the status of the target observation. It supports prediction, fallback and alert policies, with separate scores for direct forecasts and complete services. The experiments use historical records. Simulated input delays and bulletin timestamps do not prove real-time delivery.

![Three observed data streams showing an SDO/AIA 193 Å solar image, the May 2024 Kyoto Dst storm profile, and September 2025 radial solar-wind speeds from Solar Orbiter and Parker Solar Probe.](docs/assets/benchmark-observations.png)

*Examples of real observations. The panels use separate historical periods. Gaps in the spacecraft traces are missing or filtered measurements.* [Figure sources and credits](docs/assets/benchmark-observations.md)

## Reproduce the main comparisons

[**Download the offline study kit**](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/value/SpaceWx-Bench-Value.zip) · [Integrity and scope](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/value) · [Full instructions](reproduce/VALUE.md)

For D2 from provider files, read the [observation replay correction](reproduce/VALUE.md#reissue-d2-from-observations) before using the weight runner. The original offline package is unaffected.

Use Python 3.11 with NumPy 2.2.6 and threadpoolctl 3.6.0. From the extracted directory, run the following offline with a new destination.

~~~sh
python -B reproduce/check_value.py run
~~~

The kit runs forecasts from dated records, evaluates policies, checks delay sensitivity, and recreates five main tables. It includes the four original packages. Reissuing models from provider observations and refitting are separate workflows with additional dependencies.

## What is a forecast update worth?

- **[Choose a new day of data](experiments/refresh/README.md)** for D2. Use the [offline ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/refresh/SpaceWx-Bench-Refresh.zip) to submit a policy, [enter a new model](experiments/refresh/entry.md), or inspect [the paired results](experiments/refresh/evidence.md). These experiments simulate delays on processed archives. They cannot establish operational skill.
- **[Allow individual files to arrive late](experiments/arrival/README.md)** for D4–D6. Reconstruct each date from archived messages. Compare a forecast to the observation printed in that file. See the [estimates and controls](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/arrival).

## Additional tasks

- **[D6 solar radio flux](experiments/radio/README.md)**. Forecast the reported 10.7 cm solar flux from dated observations and issued forecasts. Use the [offline package](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/radio/SpaceWx-Bench-Radio.zip) to enter predictions sequentially or [inspect the scores](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/radio). The choice of which observation is available can reverse a comparison at the same deadline.
- **[Inspect a forecast archive](experiments/inspection/README.md)**. When timestamps or observations are incomplete, choose which records to recover to establish two rankings. [Offline package](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/inspection/SpaceWx-Bench-Inspection.zip) · [Results and bounds](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/inspection)

## Quick start

Run from the source root with Python 3.11. The first example needs only the standard library and the files in this checkout.

```sh
python -IBS reproduce/schedules.py --check
python -IBS reproduce/bulletins.py --task D5 --period 2026 --out .replay/flare
```

Inspect `.replay/flare/decisions.csv`. With a five-minute allowance, the last scheduled update changes the forecast probability on 39 of 273 days. The paired Brier difference is about −0.00277 with an interval crossing zero. Use a fresh output directory for every run.

| Goal | Entry |
|---|---|
| Explore a historical forecast correction | [Rebuild a small database](reproduce/PORTABLE.md#trace-an-archived-correction) |
| Train on dated examples | [Probability forecasts](reproduce/PORTABLE.md#try-a-chronological-prediction-problem) · [Single-lead regression](examples/fit/README.md) |
| Add your own forecasts | [27 template descriptions](benchmark/update-tasks.json) · [Choose a scorer](reproduce/UPDATES.md#enter-a-new-forecast) |
| Try the deadline tasks with no repository checkout | [Download ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/updates/SpaceWx-Bench-Deadlines.zip) · [Read examples](reproduce/PORTABLE.md) |
| Check missing files or observations | [Timing examples](examples/archive-timing/README.md) · [Shared observations](examples/shared-verification/README.md) |
| Reconstruct results | [108-table subset or 156-table replay](reproduce/UPDATES.md) · [Input terms](docs/UPDATE-SOURCES.md) |

## Datasets

| Study | Target | Leads or deadlines | Calendar |
|---|---|---|---|
| D1 | Near-Earth magnetic field magnitude from Wind | 24, 48, 72 h | 2,076 scheduled forecasts |
| D2 | Dst, Kp and Dst threshold entry | 24, 48, 72 h, entry to window end | Registered Dst, three rolling periods and within-year forecasts for 1975–2025 plus January–September 2026 |
| D2 + D4 | [Kp ≥ 5 probability](experiments/replication/README.md) for the same three-hour bin | 24, 48, 72 h before bin start | 43,416 dated rows under three clocks. At 72 h the short bulletin has no coverage |
| D3 | Local radial wind speed, trained on the other mission | 24, 48, 72 h | 1,566 forecasts toward Solar Orbiter and 2,421 toward Parker Solar Probe |
| D4 and D5 | Three-hour Kp and daily R3+ probability, verified with X1+ peaks | Four twice-daily slots across two dates | 49,284 scheduled decisions in 2023–September 2026 |
| D4 daily maximum | Largest of eight Kp values in one UTC day | 72, 48, 24 h **before day start** | 4,107 decisions with weekly and short forecasts |
| D5 daily extension | Probability of an X1+ peak | 72, 48, 24 h **before day end** | 15,063 decisions from 2013 through September 2026 |
| D6 | [Observed 10.7 cm solar radio flux](experiments/radio/README.md) | 24, 48, 72 h to measurement midpoint, with a separate start-of-window study | 5,021 days, 8,490 held-out learning keys and 24 forward folds |

The [multi-horizon calendars](docs/UPDATES.md#multi-horizon-calendars) specify which records overlap. A daily maximum forecast cannot locate a three-hour peak. In the [Kp exercise](experiments/outlook/README.md) the weekly forecast makes three full days possible. An [evening forecast](experiments/seven/protocol.md) gives both a trajectory and a daily aggregate. On 2,568 matched paths, masking the trajectory and keeping a compatible aggregate determined 96 strict rankings. [Changing the version](experiments/evening/revisions.md) can invalidate such inferences.

## Single-lead reference

The following schedules retain the original primary leads. Their counts differ from those of the [forecast updates](docs/UPDATES.md) above and the [input-filtered release](reproduce/README.md#original-v110-release).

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

For forecast updates, use the [replay instructions](reproduce/UPDATES.md) and [result inventory](benchmark/update-results.json). The full study includes 156 tables. The smaller check rebuilds 108 offline. Neural rescoring uses archived predictions. Model fitting and independent raw-input checks are separate options.

For the [earlier single-lead paper](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/paper), use the [locked Python 3.11 CPU environment](reproduce/VERIFY.md) from a fresh checkout.

```sh
python -B reproduce/replay_paper.py --run .replay/audit
```

This checks 371 input identities, rebuilds the calendars, fits the baselines and verifies 75 tables. Look for `passed` in `.replay/audit/paper-verification.json`. See the [complementary experiments](reproduce/STUDIES.md) for five decision tables, the MagNet refit, instrument audits and rescoring of Ap, image-age and storm results. [Check the manuscript tables](reproduce/TABLES.md) to run the two sensitivity studies, rebuild 66 rows and verify the two event cohorts. [Regenerate all 11 figures](reproduce/FIGURES.md) in a separate plotting environment. Image feature extraction is separate. Both Windows and Linux checks were run by the authors. [Report a reproduction](reproduce/VERIFY.md#report-a-reproduction)

The [original replay](reproduce/README.md#original-v110-release) uses input-filtered rosters and retains the 26 original score rows. Its sample counts differ from the schedules above. [Versioned archives](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md) · [Experiment guide](experiments/README.md)

## Related benchmarks

[SuryaBench](https://www.nature.com/articles/s41597-026-06552-5) provides six heliophysics applications including near-Earth background wind speed. D1 predicts field magnitude. D3 tests transfer of local radial speed across spacecraft. [NOAA MagNet](https://www.drivendata.org/competitions/73/noaa-magnetic-forecasting/) evaluates current- and next-hour Dst. The rolling D2 study uses 24, 48 and 72 hours. Our [MagNet replay](experiments/magnet/README.md) checks unequal coverage on the official test period.

Flare comparisons already use common samples and handle missed forecasts. SpaceWx-Bench also tracks dates excluded before submission, tests decisions in later periods and checks which rankings share a feasible set of missing observations. [Barnes et al.](https://doi.org/10.3847/0004-637X/829/2/89) · [Leka et al.](https://doi.org/10.3847/1538-4365/ab2e12)

## Citation and data terms

Project code is MIT licensed. The [additional source terms](docs/UPDATE-SOURCES.md) cover the newer observations and forecasting products. Record the exact source commit, calendar or original roster, and fallback used. Cite the benchmark and the providers whose observations or checkpoints you use. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
