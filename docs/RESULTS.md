# Guide to the comparisons

[Data and splits](DATA.md) · [Submit forecasts](../reproduce/CALENDAR.md) · [Rebuild the core results](../reproduce/VERIFY.md) · [Check the other experiments](../reproduce/STUDIES.md)

The main schedule keeps every eligible issue, including times when no forecast can run or no target can be verified. The original release used different rosters. All results below concern historical data. A positive A-minus-B error gap favors B.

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

The four rows use persistence for D1 and D2 and 400 km/s for D3. An alternative field-only fallback reduces the Wind difference to −0.007 nT. Dst-only Ridge reduces the D2 difference to −0.160 nT. The intervals measure sampling variability on observed targets. The unknown observations on a fixed schedule require a separate calculation. [Loss decomposition](../experiments/calendar-selection/README.md) · [Model and policy comparisons](../experiments/coverage-robustness/README.md)

On Solar Orbiter the relaxed rule wins at midnight with 400 km/s and loses with the last scheduled speed. This reversal survives in 88.7% of six-orbit resamples on measured dates. Requiring the same reversal for every allowed missing speed reduces that fraction to 65.2%. Moving 6.52 percentage points of weight between two orbits can break the guarantee. [Orbit weights and unknown speeds](../experiments/time-transfer/orbit-mix/README.md)

With mean absolute error (MAE) we can bound the paired gap without imposing a maximum value on a missing observation. The Solar Orbiter midnight reversal survives this check. On the 2026 arc the all-hour ordering changes with the loss. [MAE results and interpretation](../experiments/absolute-loss/README.md)

### Does admitting incomplete training histories help?

We expanded the earlier training sets and repeated the same four tests with unchanged model settings, issue rules and fallback predictions. The broader service's measured RMSE rose by **0.075 nT** on Dst and **0.643 km/s** on PSP. Both paired 95% intervals exclude zero. Wind and Solar Orbiter intervals include zero. The effect on all PSP dates remains uncertain because 469 speeds are unverified. [Design, all four estimates and checks](../experiments/training-coverage/README.md)

## Does the score change later decisions?

Select a strict tree or Dst-only Ridge using either past dates where both issued (Common) or all past dates, with gaps filled (Service). Deploy each selection on every issue in the next quarter, using the same backup for both. We changed only what the tree provides when the strict version cannot forecast. **Last** repeats the most recent Dst. **Native** uses the same fitted tree's handling of missing values.

| Test | Tree missed | Choices differ, Last | Change, nT | Choices differ, Native | Change, nT |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1976–84 | 75.3% | 27/36 | −2.182 | 6/36 | −0.005 |
| 1998–2009 | 8.5% | 17/48 | −0.039 | 0/48 | 0.000 |
| 2024–25 | 8.1% | 2/8 | +0.296 | 0/8 | 0.000 |

Negative means lower pooled test RMSE after selecting on all dates. With Last, Service always chose Ridge in 1976–84, tying a fixed strategy. With Native, the early gap spans zero [−0.102, +0.108] and a fixed tree has the lowest point error. Changing the backup shifts the early contrast by +2.176 nT [+1.350, +3.008]. In the two later periods, the validation rules make identical selections with Native. [Original design and controls](../experiments/dst-history/decision/README.md) · [Four backup rules and estimates](../experiments/dst-history/decision/backup/README.md)

![Changing the backup nearly eliminates the early gap between validation rules. Bars and point estimates show pooled RMSE and paired uncertainty.](assets/backup.png)

**Holding the forecasts fixed.** What if a service failed to deliver more of its valid predictions? We simulated this for the tree on the same historical weather. At 75% additional failures in 1998–2009, the gap changes from −0.039 to −2.286 nT. Both selectors suffer. The one accounting for the backup loses less and always chooses Ridge at this rate. [Prespecified intervention and all rates](../experiments/dst-history/decision/delivery/README.md)

![A controlled Dst experiment. As the tree delivers fewer of its forecasts, both selection procedures lose accuracy. The loss is smaller when accounting for fallback.](assets/delivery.png)

## What transfers to another period?

| Test | Finding and boundary |
| --- | --- |
| [Wind, 2007–09](../experiments/wind-history/README.md) | With matched short training histories the earlier measured gap is +0.045 nT using persistence and +0.144 nT using target mean. The recent sign reversal does not recur. |
| [Dst, 1997–2009](../experiments/dst-history/README.md) | Of 37,976 issues, 3,123 have incomplete inputs. A strict tree leads Dst-only Ridge by 0.741 nT on shared dates and by 0.170 nT after persistence fallback. The paired shift is +0.570 nT [0.341,0.829]. |
| [Solar Orbiter, 2026](../experiments/time-transfer/README.md) | A separate partial orbit repeats the 00 UTC reversal. Only four additional measured forecasts matter. Of 24 overlapping issue phases, 11 give this reversal, five the reverse and eight the same winner under both rules. |
| [Helios 2 to Pioneer Venus Orbiter](../experiments/time-transfer/README.md) | Training and evaluation span different solar cycles. The measured winner stays the same. Neither full-calendar ranking is individually resolved. Mission and instrument changes coincide with time. |

The original complete-input Dst roster omits eight of 16 targets at or below −200 nT, all in May 2024. The earlier calendar would lose 13 of 42 such targets across three episodes. Neither period supports a general claim that missing inputs select harder cases.

## Can all these rankings hold at once?

![Two real examples. A reversal on Solar Orbiter depends on issuance hour. The two Pioneer Venus Orbiter rankings share missing observations and cannot both favor strict issuance.](assets/crossing.png)

A is relaxed autoregression and B is strict issuance of the same model. For each missing speed in [125,1000] km/s the **same value** must be used for all forecasts of that physical target. The joint range can rule out an ordering that appears possible from the two separate intervals. The range is a sensitivity assumption. Widening it to [0,1500] restores the possibility of B winning twice on Pioneer Venus Orbiter.

With a third entry, a trailing median, there are 586 possible pairs of first places if we read each policy independently across 100 correlated schedules. Requiring a common set of outcomes removes 81 combinations. Eleven pass every two-inequality check. Under just one policy, joint testing removes **zero** further contenders. These counts measure logical restrictions on the tested schedules. All measured winner pairs remain feasible. [Definitions, negative results and audit](../experiments/time-transfer/README.md)

**How close can both services get to first place?** In a post hoc analysis, **77 of those 81 pairs** can get within 1 km/s under both rules for some shared values of the missing speeds. The four exceptions come from a single partial Solar Orbiter orbit. Large common errors can make RMSE gaps small. Use [`--near-first`](../experiments/time-transfer/near-first.md) for bounds on this tolerance.

## Which missing verification should you check first?

The [verification audit](../experiments/review-intervals/README.md) asks if any one reading could guarantee both winners. In 443 unresolved D3 midnight outages, 136 were impossible to settle with one observation, even for the most favorable value in range. Only 262 could be settled using an actual hidden value. Selecting by disagreement settled **179**. A simple rule based on the median of the visible readings settled **262**, matching the empirical distribution. [Controls with the same information](../experiments/review-intervals/controls/README.md)

![D3 midnight has 443 unresolved windows, 307 possible in principle and 262 attainable using the true values. The share settled by one observation is far lower in D2.](assets/review-intervals.png)

These are overlapping simulations. On 100 schedules with actual gaps, 23 already had guaranteed winners, 61 could never gain both guarantees in one step, and 16 could in principle. Only one of the 40 candidate times had any timestamp in the selected instrument archive. No missing label was restored. [Limits of the archive check](../experiments/review-intervals/support/README.md)

Use `--review-hours K` for width reduction and `--review-decision` for the one-reading decision in [your own submissions](../reproduce/CALENDAR.md#prioritize-missing-verifications).


## How do the older scores map to the tasks?

**Registered release IDs.** In v1.1.0 paths and score files, D1 maps to `c1`, D2 to `c2`, and D3 to `c5-solo` (PSP → Solar Orbiter) or `c5-psp` (Solar Orbiter → PSP). Older documents refer to D3 as `C5`. The scorer also accepts `c3-solo` and `c3-psp`. The SEP and CME companion archives use `C3` and `C4`, respectively.

## What changes with different archives and observations?

**Wind images and selection.** With 346 shared forecasts, RMSE was 4.038 nT for Surya plus scalars and 3.984 nT for scalars. The apparent 13.6% advantage uses 4.671 nT for the scalar model on all 491 original dates. This is a change in the sample. [Reference scores](../experiments/coverage-masks/README.md)

**MagNet.** On the official historical test period, replacing all 25,266 reference issues with the 20,526 common issues changes the strict-minus-reference RMSE gap from −1.149 to +0.377 nT. With the reference as backup the full gap is +0.286 nT. Each 95% interval includes zero. [Registered refit](../experiments/magnet/README.md)

**Ap bulletin choice.** Replacing two disputed NOAA forecasts moves the midnight paired gap from −0.365 to −0.254 Ap. The second 95% interval includes zero. A larger scan finds 121 next-day disagreements on 2,397 common bulletin dates. The service gap changes from −0.402 to −0.111 Ap. [What the two checks compare](../experiments/ap/README.md)

**Shared measurements across forecast horizons.** Hiding 10% of measured times on the original PSP roster allowed more rankings to be determined when a target shared across three leads had to take one value. The fraction increased from 83.3–91.1% to 97.2–99.6% across mask designs. On six reserved Helios 2 orbits, the primary mask yielded 20.62% narrower bounds, yet none of 6,000 trials settled the close comparison. [Masking and recovery](https://github.com/ZubinZhou/SpaceWx-Bench/tree/cdc32c43a5fa4e074556f2bb9b5dee3d3b72aaaf/companions/verification-followup/d3)

**Image age and storms.** The matched image-age analysis covers 39 of 308 D1 dates and 585 of 5,335 D2 dates in 2023–24. It compares images at most 72 hours old with those 21–35 days old. The old-minus-recent gaps were −0.065 and −1.022 nT. Both intervals span zero. None of the 585 measured D2 targets reaches Dst ≤ −100 nT. A separate study starts with all such targets in the two image folds. On 58 targets with complete histories, recent images plus scalars trail scalars alone by 0.58 nT. On all 69 grid targets with training-mean filling, the same gap becomes −2.49 nT. Removing the May 2024 storm changes it to +0.82 nT. All three resampling intervals include zero. The 69 targets are part of the 210 hourly observations across 18 storms. [Age study](https://github.com/ZubinZhou/SpaceWx-Bench/tree/00d97c598dfee7479df773b9bdcbd0ba9ad22725/companions/surya-image-age) · [Storm forecasts](../experiments/storm-grid/README.md)

**Earlier rosters.** The [image coverage study](../experiments/c1-spatial-control/coverage/README.md), [fallback scores](../experiments/scalar-fallback/README.md), [original D3 analysis](../experiments/c5-missing-truth/README.md) and [transfer of frozen forecasts](../experiments/archive-transfer/README.md) have separate populations. Compare counts and splits before reusing a score.
