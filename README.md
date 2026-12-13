# SpaceWx-Bench

**SpaceWx-Bench: Evaluating Space Weather Forecasts under Unequal Coverage**

[Try a small example](#quick-start) · [Train a model](examples/fit/README.md) · [Evaluate your forecasts](reproduce/CALENDAR.md) · [Reproduce the results](reproduce/VERIFY.md) · [Public tables](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/outputs) · [Research draft and Overleaf](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/coverage-robustness/paper)

Which forecast should you trust if models predict on different days and some observations never arrive? SpaceWx-Bench fixes when a forecast is due, then records input availability, forecast issuance and verification separately. It evaluates three continuous forecast tasks and two separate event extensions.

A solar-image model appeared to lower Wind RMSE by **13.6%**. On the 346 issues it shared with the reference, it scored 4.038 versus 3.984 nT. On historical Dst forecasts, changing the validation sample changed which service would run in **27 of 36** later quarters. In other periods, the benefit vanished or changed sign.

[Datasets](#datasets) · [Model comparisons](#when-does-a-ranking-survive-a-change-of-fallback) · [Choosing a service](#does-the-score-change-later-decisions) · [Historical tests](#what-transfers-to-another-period) · [Winner sets](#can-all-these-rankings-hold-at-once) · [Review priorities](#which-missing-verification-should-you-check-first) · [Other studies](#research-follow-up) · [Sources and terms](SOURCES.md)

![Three observed data streams showing an SDO/AIA 193 Å solar image, the May 2024 Kyoto Dst storm profile, and September 2025 radial solar-wind speeds from Solar Orbiter and Parker Solar Probe.](docs/assets/benchmark-observations.png)

*Examples of real observations. The panels use separate historical periods. Gaps in the spacecraft traces are missing or filtered measurements.* [Figure sources and credits](docs/assets/benchmark-observations.md)

## Quick start

**Inspect the data without downloading it.** From the repository root with Python 3.11, check the four templates and print the schedules, verification counts and number of splits. This first command only uses the standard library.

```sh
python -B reproduce/dataset_catalog.py
```

[Data guide](docs/DATA.md) · [Machine-readable catalog](benchmark/datasets.json) · [Run only D1, D2 or D3 with a fitted example](reproduce/CALENDAR.md#run-one-dataset)

**Try the ranking problem offline.** These two examples also require NumPy and SciPy.

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3
python -B benchmark/joint_bounds.py examples/shared-verification/example.csv --limits 125 1000
python -B benchmark/possible_winners.py examples/shared-verification/three-services.csv --limits 0 1
```

In the first toy case, either service can win under each rule. The same missing speed cannot make B win twice. Look for `"excluded": ["BB"]`. The second case shows why a model able to beat each rival separately might never finish first. [Inputs and interpretation](examples/shared-verification/README.md)

**Use real observations.** [Build calendars](reproduce/CALENDAR.md#rebuild-and-check), then submit `issue_utc,target_utc,prediction` for the issues your method serves. The `score`, `compare`, `policies`, `absolute` and `winners` commands use the same files. A [feature-only example](examples/calendar-external/README.md) builds a new method for all four forecast directions. Or use the [nine training folds](examples/fit/README.md) to fit a model and predict one issue at a time.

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

A fallback supplies a forecast when the method abstains. Keep each submission fixed. Compare A and B on shared measured dates and then on all measured dates with the same fallback for both. The table shows RMSE of A minus B. Negative favors A.

| Model A vs B | Shared measured | Shared RMSE gap | With default fallback | With an alternative |
| --- | ---: | ---: | ---: | ---: |
| D1 strict multichannel vs field-only Ridge | 491 | −0.012 nT | +0.324 nT | −0.018 nT |
| D2 strict tree vs Dst-only Ridge | 8,055 | −1.196 nT | −0.485 nT | — |
| D3 strict AR vs trailing median, Solar Orbiter | 375 | −13.19 km/s | −9.90 km/s | −10.93 km/s |
| D3 strict AR vs trailing median, PSP | 223 | −12.95 km/s | −8.85 km/s | −9.14 km/s |

A negative difference favors A. D1 uses persistence with training mean backup, then the training mean alone. D2 uses persistence. Its 95% interval widens across zero on the measured calendar [−0.971, +0.047] nT. D3 uses 400 km/s, then the last available scheduled speed if present and 400 otherwise. Both D3 **model** rankings remain unresolved when unmeasured speeds may take any value in 125–1,000 km/s.

### What changes on the full schedule?

Holding the model fit fixed isolates the contribution of newly served dates. The strict and expanded rules issue identical forecasts whenever both predict. On the measured schedule, the comparison depends on what the strict service would have used on its skipped dates.

| Target | Common measured | Newly served and measured | Expanded RMSE | Strict RMSE | Difference [95% interval] |
| --- | ---: | ---: | ---: | ---: | ---: |
| D1 Wind | 491 | 180 | 4.363 | 4.702 | −0.340 [−0.552, −0.176] nT |
| D2 Dst | 8,055 | 705 | 21.941 | 22.635 | −0.694 [−1.148, −0.271] nT |
| D3 Solar Orbiter | 381 | 15 | 98.93 | 100.07 | −1.14 [−3.15, +0.29] km/s |
| D3 PSP | 224 | 37 | 85.00 | 86.50 | −1.50 [−2.87, −0.18] km/s |

The four rows use persistence for D1 and D2 and 400 km/s for D3. An alternative field-only fallback reduces the Wind difference to −0.007 nT. Dst-only Ridge reduces the D2 difference to −0.160 nT. The intervals measure sampling variability on observed targets. The unknown observations on a fixed schedule require a separate calculation. [Loss decomposition](experiments/calendar-selection/README.md) · [Model and policy comparisons](experiments/coverage-robustness/README.md)

With mean absolute error (MAE) we can bound the paired gap without imposing a maximum value on a missing observation. The Solar Orbiter midnight reversal survives this check. On the 2026 arc the all-hour ordering changes with the loss. [MAE results and interpretation](experiments/absolute-loss/README.md)

### Does admitting incomplete training histories help?

We expanded the earlier training sets and repeated the same four tests with unchanged model settings, issue rules and fallback predictions. The broader service's measured RMSE rose by **0.075 nT** on Dst and **0.643 km/s** on PSP. Both paired 95% intervals exclude zero. Wind and Solar Orbiter intervals include zero. The effect on all PSP dates remains uncertain because 469 speeds are unverified. [Design, all four estimates and checks](experiments/training-coverage/README.md)

## Does the score change later decisions?

We compared two ways to choose between a strict tree and Dst-only Ridge each quarter. One uses past dates with both forecasts. The other includes missed forecasts filled with persistence. Both are evaluated on **all issues of the following quarter**, with the same fallback.

| Test | Tree missed | Choices differed | Next-quarter RMSE change, nT |
| --- | ---: | ---: | ---: |
| 1976–84 | 75.3% | 27/36 | −2.182 |
| 1998–2009 | 8.5% | 17/48 | −0.039 |
| 2024–25 | 8.1% | 2/8 | +0.296 |

Negative means lower pooled error after selecting on all dates. In the first period that rule always chose Ridge, tying a fixed strategy. Its advantage did not persist in the two previously studied periods. [Fixed design, quarterly figure and controls](experiments/dst-history/decision/README.md)

**Holding the forecasts fixed.** What if a service failed to deliver more of its valid predictions? We simulated this for the tree on the same historical weather. At 75% additional failures in 1998–2009, the gap changes from −0.039 to −2.286 nT. Both selectors suffer. The one accounting for the backup loses less and always chooses Ridge at this rate. [Prespecified intervention and all rates](experiments/dst-history/decision/delivery/README.md)

![A controlled Dst experiment. As the tree delivers fewer of its forecasts, both selection procedures lose accuracy. The loss is smaller when accounting for fallback.](docs/assets/delivery.png)

## What transfers to another period?

| Test | Finding and boundary |
| --- | --- |
| [Wind, 2007–09](experiments/wind-history/README.md) | With matched short training histories the earlier measured gap is +0.045 nT using persistence and +0.144 nT using target mean. The recent sign reversal does not recur. |
| [Dst, 1997–2009](experiments/dst-history/README.md) | Of 37,976 issues, 3,123 have incomplete inputs. A strict tree leads Dst-only Ridge by 0.741 nT on shared dates and by 0.170 nT after persistence fallback. The paired shift is +0.570 nT [0.341,0.829]. |
| [Solar Orbiter, 2026](experiments/time-transfer/README.md) | A separate partial orbit repeats the 00 UTC reversal. Only four additional measured forecasts matter. Of 24 overlapping issue phases, 11 give this reversal, five the reverse and eight the same winner under both rules. |
| [Helios 2 to Pioneer Venus Orbiter](experiments/time-transfer/README.md) | Training and evaluation span different solar cycles. The measured winner stays the same. Neither full-calendar ranking is individually resolved. Mission and instrument changes coincide with time. |

The original complete-input Dst roster omits eight of 16 targets at or below −200 nT, all in May 2024. The earlier calendar would lose 13 of 42 such targets across three episodes. Neither period supports a general claim that missing inputs select harder cases.

## Can all these rankings hold at once?

![Two real examples. A reversal on Solar Orbiter depends on issuance hour. The two Pioneer Venus Orbiter rankings share missing observations and cannot both favor strict issuance.](docs/assets/crossing.png)

A is relaxed autoregression and B is strict issuance of the same model. For each missing speed in [125,1000] km/s the **same value** must be used for all forecasts of that physical target. The joint range can rule out an ordering that appears possible from the two separate intervals. The range is a sensitivity assumption. Widening it to [0,1500] restores the possibility of B winning twice on Pioneer Venus Orbiter.

With a third entry, a trailing median, there are 586 possible pairs of first places if we read each policy independently across 100 correlated schedules. Requiring a common set of outcomes removes 81 combinations. Eleven pass every two-inequality check. Under just one policy, joint testing removes **zero** further contenders. These counts measure logical restrictions on the tested schedules. All measured winner pairs remain feasible. [Definitions, negative results and audit](experiments/time-transfer/README.md)

**How close can both services get to first place?** In a post hoc analysis, **77 of those 81 pairs** can get within 1 km/s under both rules for some shared values of the missing speeds. The four exceptions come from a single partial Solar Orbiter orbit. Large common errors can make RMSE gaps small. Use [`--near-first`](experiments/time-transfer/near-first.md) for bounds on this tolerance.

## Which missing verification should you check first?

The [verification audit](experiments/review-intervals/README.md) asks if any one reading could guarantee both winners. In 443 unresolved D3 midnight outages, 136 were impossible to settle with one observation, even for the most favorable value in range. Only 262 could be settled using an actual hidden value. Selecting by disagreement settled **179**. A simple rule based on the median of the visible readings settled **262**, matching the empirical distribution. [Controls with the same information](experiments/review-intervals/controls/README.md)

![D3 midnight has 443 unresolved windows, 307 possible in principle and 262 attainable using the true values. The share settled by one observation is far lower in D2.](docs/assets/review-intervals.png)

These are overlapping simulations. On 100 schedules with actual gaps, 23 already had guaranteed winners, 61 could never gain both guarantees in one step, and 16 could in principle. Only one of the 40 candidate times had any timestamp in the selected instrument archive. No missing label was restored. [Limits of the archive check](experiments/review-intervals/support/README.md)

Use `--review-hours K` for width reduction and `--review-decision` for the one-reading decision in [your own submissions](reproduce/CALENDAR.md#prioritize-missing-verifications).

## Reproduce the results

After [installing the locked Python 3.11 environment](reproduce/VERIFY.md), run one command from a fresh checkout.

```sh
python -B reproduce/replay_paper.py --run .replay/audit
```

The command checks 371 input identities, rebuilds the calendars, fits the baselines, scores submissions and verifies **75 tables**. Check `.replay/audit/paper-verification.json` for `passed`. The authors tested this workflow on Windows and Linux. The [replay guide](reproduce/VERIFY.md) distinguishes exact matches from numerical tolerance. [Check or report a reproduction](reproduce/VERIFY.md#report-a-reproduction). A [quick offline example](#quick-start) needs no observations. Optional image and event analyses have [separate workflows](experiments/README.md).

The original v1.1.0 release remains available. Its input-filtered rosters and 26 score rows differ from the expanded calendars. [Original replay](reproduce/README.md#original-v110-release) · [Original submission example](examples/c5-solo/README.md) · [Score two original submissions](benchmark/README.md#compare-two-models) · [All archives](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md)

## Research follow-up

- **Ap product sensitivity.** With a 23:45 UTC cutoff, pairing reduces Australia's apparent RMSE advantage from **0.687 to 0.203 Ap** in the original replay. On 2,397 matched dates the midnight fallback difference (ASWFC minus NOAA) changes from **−0.402** with RSGA to **−0.111 Ap** with daypre. Only the second interval includes zero. [Product audit and replay](https://github.com/ZubinZhou/SpaceWx-Bench/tree/cdc32c43a5fa4e074556f2bb9b5dee3d3b72aaaf/companions/verification-followup/ap)
- **D3 missing observations.** With 10% of measured hours hidden on the original PSP sample, using one verifying speed per spacecraft hour across three leads raises the share of masks with a definite ranking from **83.3–91.1% to 97.2–99.6%**. On six reserved Helios 2 orbits, the primary mask gives **20.62%** narrower bounds and the close comparison remains unresolved in all 6,000 trials. [Masking and recovery](https://github.com/ZubinZhou/SpaceWx-Bench/tree/cdc32c43a5fa4e074556f2bb9b5dee3d3b72aaaf/companions/verification-followup/d3) · [Original bounds](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ab5c51613697aa0900ef33b42e2c4ef739dcb74a/companions/coverage-followup/d3)
- **Surya image age.** On matched 2023–2024 issues, the same frozen Surya pipeline compared images observed within 72 hours before issue with registered 21–35-day images. The old-minus-recent RMSE difference was **−0.065 nT** on D1 (39/308 issues) and **−1.022 nT** on D2 (585/5,335 issues). Both paired 95% intervals span zero. [Historical replay and version-clock audit](https://github.com/ZubinZhou/SpaceWx-Bench/tree/00d97c598dfee7479df773b9bdcbd0ba9ad22725/companions/surya-image-age) The D2 image-age panel covers 0 of 58 issues with verifying Dst ≤ −100 nT. A separate outcome-selected analysis covers all 58 issues in 16 episodes. Old minus recent RMSE was +0.87 nT [−7.00, +6.62]. [Storm forecasts and rescoring](https://github.com/ZubinZhou/SpaceWx-Bench/tree/6c7dca3d7740bd6742389d802dc3e82e63227a9d/companions/unified-calendar/storm) · [Earlier six-case analysis](https://github.com/ZubinZhou/SpaceWx-Bench/tree/cdc32c43a5fa4e074556f2bb9b5dee3d3b72aaaf/companions/verification-followup/storm)

The [earlier image coverage analysis](experiments/c1-spatial-control/coverage/README.md), [original fallback scores](experiments/scalar-fallback/README.md), [original D3 analysis](experiments/c5-missing-truth/README.md) and [transfer of frozen submissions](experiments/archive-transfer/README.md) use their own registered populations.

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
| [`examples/`](examples/) | Model fitting and end-to-end forecast submissions |
| [`experiments/`](experiments/) | Coverage masks, fallback, spatial controls, missing verification and the MagNet replay |

The [full-materials branch](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md) holds registered archives and their supporting material. The [v1.1.0 release](https://github.com/ZubinZhou/SpaceWx-Bench/tree/v1.1.0) remains available for exact replay. Released packages are pinned by commit and SHA-256 in [`ARTIFACTS.json`](ARTIFACTS.json).

## Citation and data terms

Project code is MIT licensed. Record the exact source commit, calendar or original roster, and fallback used. Cite the benchmark and the providers whose observations or checkpoints you use. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
