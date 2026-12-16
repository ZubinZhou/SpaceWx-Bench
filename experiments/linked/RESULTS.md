# Results and reading guide

All examples concern historical records already inspected in some form. The [questions](DESIGN.md), [implementation choices](CONTROLS.md), [secondary contrasts](SECONDARY.md) and [follow-up control](ROUTE.md) record the order of analysis. None is a prospective registration. We report two kinds of evidence separately. An exact failure set refutes a guarantee on an archive. A paired interval describes sensitivity to sampling calendar blocks, conditional on the years, forecasts, labels and settings.

## One decision can be wrong in either direction

Compare a calibrated Kp classifier with the same classifier calibrated jointly with a bulletin. Both are trained on matched records. If no eligible bulletin survives, both use the same classifier calibrated on the larger training schedule. At every lead include all scheduled decisions. We consider a switch only if the worst average Brier reduction exceeds zero. The units here are 1,000 times Brier.

| Header clock | Files lost at most | Separate worst | Sum isolated damage | Shared minimum |
|---|---:|---:|---:|---:|
| 2025 Feb–Dec | 9 of 664 | −0.287 | +0.674 | +0.049 |
| Same | 10 | −0.385 | +0.639 | −0.043 |
| Same | 33 | −1.386 | +0.307 | −1.131 |
| 2026 Jan–Sep | 5 of 544 | −0.044 | +0.353 | +0.250 |
| Same | 27 | −1.106 | −0.010 | −0.893 |

The 2025 additive ranking at 33 selects a feasible set, but replaying **its own** choices gives +0.416. A different shared set gives −1.131. Failure arises when missing files eliminate each other's backups. The [first failure](results/first_failure.csv) occurs at 10, 8 and 13 reports in 2025 and 8, 6 and 10 in 2026 under header, archive modification and WMO timestamp evidence. These clocks overlap. No record proves receipt.

- Across two periods, three clocks and caps of 1, 5 and 10 percent (floor), the matched comparison with equal weights and threshold zero passes all six 1% cases and none of the other twelve. Separate minima wrongly reject three. Summing isolated damage wrongly accepts six. If a missing primary triggers the model immediately, summing is exact. The eligible report universe still includes the backup files.
- Across three pairs of weights (1 to 1, 3 to 1 and 1 to 3) and three thresholds (0, 0.25, 0.50), 24 of 162 matched chain settings pass. Separate minima miss 14. Summing damage gives 46 false passes. A constant classifier reference leaves 21 passes, 13 missed by separate minima, and 40 false passes from summed damage.
- Keeping through pairs still gives seven false passes in the matched grid. Triples match the tested decisions. On the full integer scan, pairs misplace 23 of 54 first failures, including cases with no failure through the cap. Triples match all 54 but give different minima on 829 of 1,086 budget points. One can recover these thresholds without recovering every score. The [construction](METHOD.md) shows why this need not hold elsewhere.
- For solar radio flux, 240 of 960 interior settings pass. Separate minima miss 27 passes. Summing damage misses four, all under permanent loss. Next-day recovery removes the interaction. The budgets, units and denominators in the radio study differ from Kp.
- The 804 nonlinear settings combine 324 Kp chain decisions (both references) with 480 permanent solar-loss decisions. Uniform allocation and prefix replay settle 745. Cancellation and balancing settle 38 more. The other 21 need an exact solve. All decisions agree with optimization. The direct and recovered cases need only the linear calculation. These grid counts are not error probabilities.

| Task | Windows time, exact → screened | Linux time, exact → screened | Incremental peak allocation, exact → screened |
|---|---:|---:|---:|
| Kp | 0.197 → 0.124 s | 0.275 → 0.160 s | 0.073 → 0.255 MB |
| F10.7 | 2.170 → 0.561 s | 2.826 → 0.745 s | 0.460 → 2.064 MB |

Times cover all nonlinear, interior decision groups from precompiled terms. Each arm reuses a single solve per panel and weights over all needed budgets. Both avoid full trace storage. The screen uses more temporary space for sorted loads and signed sets. Measurements exclude compilation, input parsing and witness export. Peak figures use `tracemalloc`, not process RSS. See [Windows](timings/windows.json) and [Linux](timings/linux.json) for machine-dependent runs including the uniform-only control.

## Probability fusion

In the 12 active period-clock-lead cells, giving the binary bulletin indicator half weight beats the native classifier in 0 cells. Giving it 0.2 beats it in all 12. That weight was suggested after seeing the test results. The convex training optimum uses only 2023–24 within each lead and clock. It beats the native service in eight cells, none supported by both block analyses. Joint calibration beats that blend in all 12 point estimates, with both simultaneous intervals above zero only at 48 h under modification time in 2025. It also beats matched calibration in 12 point estimates but none clear both intervals. When no bulletin is eligible, the blend retains the native value and joint calibration uses calibrated fallback. [Contributions from unserved cases](results/fusion_bands.csv) make that distinction visible. At 72 h there is no bulletin coverage.

## Adding an observation or changing how a model reads it?

Each of two periods has 11,592 scheduled predictions. Keep old Dst and fresh solar wind fixed (W). Append four state summaries to the final representation (S). Also present the very same last Dst to the temporal encoder at its correct position (L). Finally expose the remaining 23 recent Dst bins (H). B uses the full series alone with the same old history and wind. S and L carry exactly the same information.

| Period | Event | S to L | L to H | Difference of the two gains |
|---|---|---:|---:|---:|
| 1993–96 | Presence | 9.21 | 1.19 | 8.01 |
| 2022–25 | Presence | 2.92 | 0.34 | 2.58 |
| 1993–96 | Entry | 0.07 | 0.91 | −0.85 |
| 2022–25 | Entry | 0.66 | 0.23 | 0.43 |
| 1993–96 | Entry 6–30 h | 0.12 | 0.09 | 0.03 |
| 2022–25 | Entry 6–30 h | 0.23 | −0.16 | 0.38 |

For TCN presence, 88.5% and 89.6% of the S to H point gains are obtained by changing the input route alone. These are descriptive ratios. The **direct** difference of gains remains positive in both periods under both simultaneous 112-comparison bands. The remaining sequence terms span zero on presence, as do tree H versus S gains of 0.77 and 0.26. The early-period TCN L to H gain on ordinary entry is supported, the later one is not. This is a model-dependent finding and does not establish the sufficiency of four features.

A new entry requires a 24-hour clear interval. If the last visible hour is already active, at most one hour of the next day can qualify for entry. This group shows presence in 555/611 and 500/567 cases, with no entries. Multiplying W's entry probability by the fraction of hours still possible saves 1.46 and 3.28 for the TCN, or 0.78 and 1.65 for 6–30 h. This rule assumes uniform mass across hours. Lowering onset risk in a period of exclusion can improve Brier scores without discovering new storms.

For 6–30 h there are 11,588 verified rolling origins and 103 distinct qualifying onset hours per period. The smaller daily schedule contains 102 and 103. At a descriptive 5% false positive rate, TCN S and H detect 9 and 11 of the first set and 9 and 15 of the second. On the rolling grid at probability 0.1 they hit 64 and 70, then 67 and 67 distinct onsets. The corresponding false alert origins are 2,161 and 2,470, then 1,395 and 1,370. Median first leads among hits are 24 and 22 h, then 18 and 17 h. Neither learner shows a stable residual Brier gain of H over S on 6–30 h. The 24 h horizon to a window end should never be read as 24 h of advance warning.

## Find a number

| Question | Evidence |
|---|---|
| Which forecasts and backup IDs are eligible? | [Kp coverage](results/coverage.csv), [training weights](results/weights.csv), [all scores](results/fusion.csv), [intervals](results/fusion_bands.csv) |
| How is an outage decision computed? | [Full grid](results/decisions.csv), [integer numerators](results/minima.csv), [worst masks](results/masks.json), [trigger order](results/orders.csv), [certificates](results/screen.csv) |
| Where does a guarantee first fail? | [Every Kp budget](results/frontier.csv), [first failure](results/first_failure.csv), [smallest failure sets](results/failure_masks.json) |
| What does the model example produce? | [Calendar scores](results/entrant/report.csv), [stressed outcomes](results/entrant/stress.csv) |
| Is the storm result stable? | [Scores](results/state_scores.csv), [primary bands](results/state_bands.csv), [year omissions](results/state_deletions.csv), [paired outcome gaps](results/state_gaps.csv), [joint sensitivity](results/pooled_bands.csv) |
| What is gained by routing the last value? | [Follow-up bands](results/route_bands.csv), [visible-state scores](results/route_scores.csv), [group contributions](results/route_parts.csv) |
| How many distinct onsets are detected? | [Daily](results/daily_recall.csv), [rolling](results/first_leads.csv), [extra daily](results/route_daily_recall.csv), [extra rolling](results/route_first_leads.csv) |

In the outage tables divide the integer numerator by its row denominator. A blank first failure means no failing cap through the last tested k. A mask key concatenates the panel fields and weights with the percent budget, or the threshold in hundredths for first failures. D6 report days and Kp files identify losses in the named scenario only. In the storm and weight tables gains are loss reductions times 1,000 except for explicitly relative contrasts. Empty interval cells denote descriptive seed scores. Empty paired scores denote no bulletin coverage. Uniform and refined fields in the main grid are the one-cap rules. The batched rule adds prefix replay.
