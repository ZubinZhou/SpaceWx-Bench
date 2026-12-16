# What changes when the information changes?

[Run the supplement](README.md) · [Design](PLAN.md) · [Task and source guide](START.md)

All dates were previously inspected. The numerical analyses here extend the 31-page article. They are neither a new holdout nor observed service performance.

## Shared bulletins

**Separate worst cases can veto an update that clears the user's requirement under every allowed common outage.** On the recent US triples, allow up to 49 of 981 reports to stay missing. Weight the first lead three times as much as each later lead. Require more than 0.1 sfu improvement in weighted mean absolute error over persistence. The separate minima give 0.0962 sfu. The shared minimum is 0.2449 sfu. This is the largest missed margin in the grid, selected after scoring. It is a guarantee on these archived uses under the stated scenario only.

[Integer minima](results/minima.csv) · [All decisions](results/choices.csv) · [Forward solver](decide.py) · [Reverse verification](audit_solar.py)

Use the original direction rule. A current report missing implies the common backup. A missing prior reading changes the trend rule to the midpoint unless it has returned. Next-day recovery only affects later uses. Count each missed report once. Compare the same forecasts, backup, deadlines, exposure and budget. Columns from nominal through known are numerators in weighted half-sfu. Divide by denominator2 for sfu. The calendar retains all verified uses including common fallbacks. Triples require three active verified predictions and protect history outside that roster.

N96, N15 and N24 cover US targets in 1996–2012, 2015–22 and 2024–September 2026. B01 and B13 cover Belgium from June 2001–2012 and 2013–September 2026. US leads are 21/45/69 h, Belgian 7/31/55 h. Use 111, 311, 131 or 113 weights. The strict thresholds 0/0.1/0.5 sfu are illustrative. Five panels × two calendars × two recovery rules × four weight vectors × four interior budgets (1/5/10/25%) × three thresholds give 960 decisions per comparison. The other 480 cells at 0/100% agree for each comparison.

| Compared with shared minimum | Both accept | Both reject | Missed acceptance | Unsupported acceptance |
|---|---:|---:|---:|---:|
| Separate worst dates by lead | 213 | 720 | 27 | 0 |
| Sum isolated damages including history | 236 | 720 | 4 | 0 |
| Treat one evenly spaced mask as a guarantee | 240 | 223 | 0 | 497 |

* Separate minima miss 27 of 240 certified passes. Eleven misses occur with recovery and 16 without, 14 on triples and 13 on full calendars. Only N24 (19) and B13 (8) contribute. Counts at the three thresholds are 16/8/3. Separate minima are lower bounds because each lead can pick its own missing dates.
* Isolated damage is exact with recovery. Without it, consecutive losses interact. The four missed passes cost at most 0.0449 sfu of margin. The observed direction of these errors is not a general bound.
* A known schedule answers a different question. At all 480 weighted configurations the scheduled replay agreed with a second reconstruction using report IDs. Its score need not cover other possible masks. The 497 cases are **not** errors of latency-aware software. No external tool was ranked.
* A false decision means disagreement with the finite-record certificate. The missed margin is the distance of the shared score from the specified threshold, not realized economic loss. The grid reuses dates and nested budgets. Frequencies are design sensitivities. The older test of **relinking** partial summaries still found no sign disagreement at its six fixed rates. Here the changes concern **how missing sets are optimized** even when the correct link is available.

## Two definitions of a storm

[All paired intervals](results/contrast.csv) · [Better of the two singles](results/better.csv) · [Contributions by outcome](results/parts.csv) · [Group counts](data/groups.csv)

Presence means at least one Dst hour at or below −50 nT in the target day. Entry requires a newly disturbed hour after 24 quiet hours. Both are scored on the same 11,592 target times per period. Starting with 48 h information, D updates Dst, W updates wind and B updates both at the 24 h decision. The reported difference subtracts the entry gain from the presence gain. A positive difference need not imply that both gains are positive.

| Brier improvement of B relative to a single input refresh | Positive difference | Both simultaneous bands above zero |
|---|---:|---:|
| W, adding Dst | 14/14 | 14/14 |
| D, adding wind | 14/14 | 10/14 |
| Relative to each endpoint's old-only error, both directions | 27/28 | 19/28 |

Absolute differences range from 1.547 to 16.648 per 1,000 and stay positive after deleting each year. The 2022–25 TCN with W gains 5.865 on presence and −0.195 on entry. Their difference is 6.060 with simultaneous bands [3.056, 9.063] and [3.294, 8.826]. All 14 descriptive differences also favor presence when comparing against the empirically better single per endpoint. Relative gains are percentages of old-only loss and differences are percentage points. For recent trees against D the relative difference is −0.581 with both bands spanning zero.

**Earlier state and coverage.** Group prefixes old and fresh refer to the wind window checked for gaps. Storm always refers to the earlier Dst day. The absence of storm means that day had no Dst hour at or below −50 nT. Clear means complete wind coverage for the specified day only. Of targets with a quiet earlier day and complete wind on that day (4,903 then 9,350), all 28 point differences remain positive and 16 clear both bands. Even this subset can have later disturbances and missing readings. Fresh wind gaps are diagnostic only. Recent earlier-storm groups with wind gaps have just 87 and 84 targets for the two windows, zero entries and only 12 and 11 occupied blocks. Their intervals are withheld.

**Outcome accounting.** Presence without entry contributes positively to all 28 differences. The other two outcome classes combined still contribute positively in 24. Columns in parts.csv divide each class sum by the full period count, so they add. The name ongoing denotes presence without qualifying entry, not a claim about a specific physical episode. These decompositions condition on verification after the decision. Different event prevalence, persistence and shared samples limit the physical interpretation. This tests the incremental predictive value of a second update, not causal synergy.

**Inference.** Within each year draw blocks with replacement, keeping the short tail, synchronizing endpoints and services. The two disjoint periods use a fixed permutation of the second set of 10,000 draws to break artificial alignment across years 29 years apart. For each of 28 and 56 days take the 95th percentile of the maximum centered absolute deviation divided by the bootstrap standard deviation over all cells of each family. Separate families cover 28 absolute contrasts, 28 relative contrasts and 196 supported strata. The remaining 28 strata retain point estimates. These bands condition on the fitted forecasts. They do not correct for prior exploration. Aligning the two periods' draw indices instead gives the same pooled counts but 82 versus 80 supported positive stratum differences. [Index-based audit](audit_pairs.py) uses direct sampled sums.

## What a participant learns

[All 36 rows](results/comparison.csv) · [Frozen submissions](results/frozen.json)

The half-weight binary blend loses to native on all 12 complete 24/48 h comparisons, across both later periods and all three clocks. The existing joint calibration beats classifier-only calibration on all 12, by 0.00077–0.00219 Brier. Both comparisons have the same directions on the 12 matched subsets. The additional matched control was included after inspecting the example because calibration alone can help. These are point comparisons. The three clocks share targets. In the six 72 h comparisons no bulletin covers the bin. Native ties the blend, and the two calibrated services tie. Empty matched sets have no score. The result illustrates how an interface can distinguish coverage from fusion, not a new model discovery or independent user adoption.
