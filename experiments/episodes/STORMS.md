# Better access to a value does not guarantee earlier warning

A new observation and a new route for an existing observation can both lower loss. The distinction matters when a model owner is deciding whether to maintain a larger live input stream. We separate the two changes, then ask how often the extra stream detects a distinct storm entry at least 18 hours early under a threshold set from the previous year's predictions.

## Same information, different route

The disturbance storm time index (Dst) tracks geomagnetic disturbance. Define activity as Dst ≤ −50 nT and entry as activity after 24 consecutive inactive hours. The three targets are any entry or any activity in the next 24 hours and any entry 6 to under 30 hours after issue. The last observed hourly Dst is two hours before the issue. This is reconstructed access. OMNI Dst is final in the early years and provisional in the recent years. Different information vintages can confound an era comparison.

All three temporal convolutional networks (TCNs) share earlier Dst history, recent solar wind and field inputs, plus four summaries including the last Dst, its activity flag and two recency indicators. They differ in the most recent 24 Dst slots.

| View | Dst in recent sequence slots | What the next change tests |
|---|---|---|
| S | Hidden | S to L repeats a scalar already available in the summaries |
| L | Only the last sample | L to H adds 23 hourly values |
| H | All 24 | S to H combines access and additional history |

Each year has separate fits. **O** uses the original linear output map. **A** adds a linear residual branch with an eight-dimensional intermediate layer. **N** inserts GELU into that same branch. The old encoder is nonlinear throughout. A and N each have 20,105 parameters and use identical initial weights, training orders, normalization and 384 optimization steps within seed and fold. The entire model is trained, so a difference can include effects on optimization and the encoder. We average probabilities from three seeds. These are controls on one model family.

### Presence of disturbance, Brier reduction × 1,000

Each period contributes 11,592 scheduled decisions. Positive S to L means a gain from routing. The primary difference is the S to L gain in A minus the same gain in N. Positive would favor a smaller routing gap under the nonlinear head.

| Period | O | A | N | A minus N | 28-day simultaneous interval | 56-day simultaneous interval |
|---|---:|---:|---:|---:|---:|---:|
| 1993–96 | 9.209 | 5.418 | 5.557 | −0.139 | [−0.666, 0.389] | [−0.603, 0.326] |
| 2022–25 | 2.917 | 2.760 | 2.527 | +0.232 | [−0.209, 0.673] | [−0.215, 0.679] |

All six S to L ensemble gains clear zero at both block lengths. Comparing only O with N in the early period would suggest a 3.652 reduction in the gap. O versus A gives a similar 3.791 reduction. The matched comparison gives no stable attribution to the activation. This does not prove equivalence. The three individual early A minus N differences are +0.835, +0.298 and −1.467. The extra L to H presence gains range from 0.337 to 1.223 and none excludes zero in this family.

For ordinary entry the primary architecture difference is −0.422 in the early period with both intervals below zero and +0.281 in the recent period with both crossing zero. For shifted entry the recent H model gains 0.346 with N relative to O, but these are different architectures. These secondary contrasts cannot substitute for the main matched comparison or establish a specific physical mechanism.

## An operating point known before evaluation

Each year after the first within an era uses its own model and the previous year's out-of-sample scores to set the threshold. Restrict calibration to issues whose 30-hour endpoint plus one hour is strictly before 5 December UTC of that previous year. Sort negative scores descending. With n negatives use the score at one-based rank floor(n/20)+1 and alarm strictly above it. Ties are excluded. No test-year prevalence or ranks enter this rule. The score distribution can shift when the model is refit.

For each unique reachable entry count at most one hit, using the earliest alarm whose target window contains the entry. Restrict verification to full windows, omitting one final origin per year for the shifted task. The primary comparison uses original L and H. The test years exclude the calibration-only first year even though the period field preserves the full era label.

| Scored years | Reachable entries | L → H hits ≥18 h | Added / lost | Recall change, pp | 28-day interval | 56-day interval |
|---|---:|---:|---:|---:|---:|---:|
| 1994–96 | 66 | 1 → 2 | 1 / 0 | +1.52 | [−3.47, 6.50] | [−3.08, 6.11] |
| 2023–25 | 82 | 17 → 14 | 1 / 4 | −3.66 | [−12.71, 5.39] | [−12.53, 5.22] |

For the six-hour minimum the counts move from 15 to 16 and from 38 to 38. In the latter case three gains offset three losses. Keeping only the first reachable entry per within-year chain of entries up to 72 hours apart yields 1 to 2 of 60 and 14 to 12 of 74 for the 18-hour test. This sensitivity is a grouping proxy, not a catalogue of physical storms.

The validation limit does not hold automatically in evaluation. False positive rates move from 3.14% to 3.03% early and from 5.86% to 5.95% recently. This corresponds to 7.11 to 6.86 and 13.08 to 13.28 false **origins** per calendar month. Multiple origins can refer to one episode. The two matched heads give 17 to 14 and 19 to 15 recent hits at 18 hours. No recall contrast clears both simultaneous bands. Results support caution about interpreting lower probability loss as better early warning. They do not establish that more history harms warning.

## Checks and files

* [Head contrasts](results/storm/heads.csv), [absolute losses](results/storm/performance.csv) and [state, year and seed sensitivities](results/storm/sensitivity.csv). A two-letter term names a head and view. A three-letter term such as ASL is loss(AS) minus loss(AL). Groups active and quiet use the last visible Dst. Positive loss reductions favor the second view. T denotes the tree comparison.
* [Fixed cutoffs](data/cuts.csv), [alarm counts and exposure](results/storm/operating.csv), [paired results](results/storm/alerts.csv) and [added and lost detections](data/matches.csv). Changes are H minus the indicated base in percentage points. A positive false positive rate change is unfavorable.
* [Two families](results/storm/families.csv) cover 132 pooled loss contrasts and 70 operating comparisons. For each length use 10,000 paired, within-year resamples of 28- or 56-day calendar blocks including partial tails. Events are assigned to their entry block and negative origins to their issue block. Center and scale each difference by its bootstrap standard deviation, then use the 95th percentile of the joint maximum absolute deviation. Families and lengths are separate. These are conditional approximations with few years and few discordant events. They do not propagate threshold selection or retraining uncertainty. The other breakdowns are descriptive.
* [Parameter records](data/parameters.json) accompany 144 new fits. All three series of model inputs, orders, initializations and output receipts were checked. A separate CPU convolution implementation reconstructs predictions to within 5.37e−7 in absolute probability. [Event verification](verify_lock.py) uses direct hourly scans and checks all cutoffs and block totals against the forecasts. [Offline verification](verify_results.py) rebuilds the two interval families and reproduces 72 linked point estimates. None of these checks provides a new holdout era.

## Optional full refitting

Use a separate environment, the exact annual OMNI2 files named `omni2_YYYY.dat` in a folder called `cache`, and [their hashes](years.json). Each fold needs the test year and twelve preceding annual files. See [provenance and terms](CREDIT.md). Different upstream vintages will fail the checks. No observation files or individual predictions are redistributed. Fresh fits can differ with software and hardware. Our training used Linux, Python 3.10, NumPy 1.26, PyTorch 2.4.1 and the linked scikit-learn 1.7.2 tree pipeline. Use CPU by default. Only use the released aggregate mode for exact published scores.

Run from the episodes folder, using fresh output folders and retaining the linked sibling. The commands below train all seeds, verify the new heads and score a separate local study. Use the published scripts for the older models in their own folder because their training receipts refer to their own design files.

```sh
python ../linked/fit.py cache original tcn 1993 1994 1995 1996 2022 2023 2024 2025
python ../linked/fit.py cache original tree 1993 1994 1995 1996 2022 2023 2024 2025
python ../linked/route_fit.py cache original last 1993 1994 1995 1996 2022 2023 2024 2025
python train.py cache new 11
python train.py cache new 37
python train.py cache new 71
python verify_heads.py cache new checks 1993 1994 1995 1996 2022 2023 2024 2025
python lock.py cache original last new checks local
python verify_lock.py cache original last new checks local
python inference.py local estimates
```

The immutable bundle audit checks the published byte identities. Newly trained forecasts have their own identities. Keep them separate.
