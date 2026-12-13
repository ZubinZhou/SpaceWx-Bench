# Recheck with mean absolute error

The [analysis plan](https://github.com/ZubinZhou/SpaceWx-Bench/blob/7136f3dea09de96b6e94af2de2653ffa256231e6/experiments/absolute-loss/protocol.md) preceded the MAE calculations on these already studied forecasts. This is a sensitivity test. Training, availability, observations, time periods and weights remain unchanged.

## Reproduce or evaluate

After the [extended CPU workflow](../../reproduce/VERIFY.md), run these commands from the repository root with the same environment.

```sh
python -B experiments/absolute-loss/run.py --run .replay/audit
python -B experiments/absolute-loss/check_cli.py --run .replay/audit
```

The first command freezes choices, scores them, compares each roster, runs independent checks and downloads six [reference tables](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/outputs/absolute). It adds `absolute` and `absolute-comparison.json` to the audit directory. The final comparison includes 58 tables. For an offline run, supply `--offline` with the cache from a completed analysis. Use `--cache` and `--expected` if these are outside the replay directory. The second command exercises all four tasks, invalid submissions and an empty overlap.

For your own pair, use the [absolute command](../../reproduce/CALENDAR.md#compare-absolute-errors). To run the synthetic tests alone, use `python -B experiments/absolute-loss/test_bounds.py` with NumPy.

## What a bound means

Subtract B's loss from A's. For an unmeasured outcome y the expression `|a−y| − |b−y|` lies between `−|a−b|` and `+|a−b|`. The endpoints occur at y = a and y = b. For unique targets, add the measured contributions with their full-schedule weights, then add and subtract the sum of weighted absolute forecast differences on unmeasured targets. No physical upper cap is required. This answers a question about a **paired difference**. Each service's own worst-case MAE can still be infinite.

The [utility](../../benchmark/absolute_bounds.py) also handles repeated physical targets, where the unknown value must be the same for every forecast. Group first and evaluate the piecewise linear sum at all prediction knots and finite interval edges. The resulting interval is sharp for one comparison. Two marginal ranges need not be attainable together. Use the separate [joint test](../time-transfer/README.md) for squared loss.

## Same-fit comparisons

For each row A issues with partial histories and B uses the stricter rule. Negative favors A. Measured MAE uses the observed population. The interval uses every scheduled issue, including unknown labels. On D3, renormalizing observations within each orbit can put the measured gap outside the scheduled interval.

| Panel | Fallback | Measured MAE gap | Full schedule with unrestricted outcomes |
| --- | --- | ---: | ---: |
| Wind, nT | Persistence | −0.298 | [−0.314, −0.263] |
| Wind | Field-only Ridge | +0.028 | [+0.009, +0.045] |
| Wind | Training mean | +0.080 | [+0.052, +0.104] |
| Dst, nT | Persistence | −0.313 | −0.313 |
| Dst | Dst-only Ridge | −0.062 | −0.062 |
| Solar Orbiter, km/s | 400 | −0.599 | [−0.530, −0.387] |
| Solar Orbiter | Last | +0.740 | [+0.497, +0.548] |
| PSP, km/s | 400 | −1.784 | [−4.615, +2.682] |
| PSP | Last | −1.390 | [−2.790, +1.557] |

`primary.csv` covers the 17 combinations in the original study. On Wind the MAE comparison with the field-only fallback has the opposite sign to the small measured RMSE gap (−0.007 nT).

`transfer.csv` gives two rows for each of 225 dependent schedule–contrast comparisons. There are 45 reversals between the two fallbacks on measured dates, 26 with signs fixed for all possible completions (25 favor A then B, one B then A). Imposing the [125,1000] km/s range changes no MAE sign determinations. On the 2026 Solar Orbiter arc, the 24 daily schedules show 14 reversals in the original direction, one opposite and nine favoring R twice. Pooling the hourly issues gives measured MAE gaps of −1.458 and +0.206 km/s. The corresponding RMSE gaps both favor R. These statements use the same predictions.

## Choosing a service

The **evaluation loss below is always MAE**. The first column of results retains the earlier [quarterly MSE choices](../dst-history/decision/README.md). The second chooses again by validation MAE. The gap is subsequent pooled MAE for Service minus Common.

| Test | MSE choices, nT | MAE choices, nT | MAE choices differ | Service wins when different |
| --- | ---: | ---: | ---: | ---: |
| 1976–84 | −1.409 | −1.614 | 31/36 | 31/31 |
| 1998–2009 | +0.098 | −0.013 | 13/48 | 6/13 |
| 2024–25 | −0.034 | +0.199 | 2/8 | 0/2 |

Early Service again ties fixed Ridge. The small gains and losses later depend on the metric and period. `validation.csv` contains all choices and validation scores. `quarterly.csv` and `annual.csv` give test results. `decision.csv` includes fixed strategies, year resampling and omissions. A blank interval denotes insufficient years.

## Verification

The independent checks use alternate observation reconstructions, signed endpoint differences, annual resamples by multiplicity, and scalar validation scores. The synthetic tests enumerate 720 small problems including repeated targets. The public CLI rejects malformed times, duplicate or invalid predictions and incomplete fallback files. Valid forecasts may abstain on every issue.
