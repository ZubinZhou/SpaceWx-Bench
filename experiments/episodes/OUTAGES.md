# When does a common outage change the answer?

Suppose a contract tolerates at most 33 missing bulletins. A model owner asks whether a 24 and 48 hour geomagnetic forecast still beats the reference. In 2025 the answer depends on whether the losses can be spread across two interruptions. One feasible counterexample suffices to refute a guarantee. One favorable example cannot establish it.

## Fix the reference, schedule and missing-file budget

For Kp the event is Kp ≥ 5. Gains are baseline minus candidate Brier scores multiplied by 1,000, with equal weight on the two lead means. Each report may supply many decisions. Remove a report from the entire stream, issue the first remaining eligible alternative for each decision and keep the full schedule. A missing report can eliminate another report's fallback. When no option remains the two services have the same terminal loss. The matched comparison therefore has zero gain there. The CSV export represents that difference by predicting the fixed reference at fallback. It preserves gains, not absolute losses of both services during an outage.

**How the loss clusters matters.** This table uses the full ordered backup policy. All six cells of the one-run column are positive. The cap is 5% rounded down and is an upper bound. The header example in 2025 actually loses 31 versions in one run and 33 in two. The clocks refer to different kinds of archival timing evidence, not reception logs. The 2026 schedule ends in September.

| Schedule | Clock | Cap / reports | One run | Two runs | Three runs |
|---|---|---:|---:|---:|---:|
| 2025 | Header | 33 / 664 | +0.597 | −0.232 | −0.528 |
| 2025 | Archive modification | 33 / 664 | +0.310 | −0.575 | −0.965 |
| 2025 | WMO | 31 / 638 | +0.715 | +0.024 | −0.256 |
| 2026 | Header | 27 / 544 | +0.447 | −0.029 | −0.285 |
| 2026 | Archive modification | 27 / 544 | +0.461 | −0.133 | −0.480 |
| 2026 | WMO | 26 / 539 | +0.606 | +0.187 | −0.041 |

A run follows adjacent eligible releases. Forcing a break where the nominal half-day grid has a gap leaves all 270 nonzero-rate Kp shared minima unchanged on this grid. This does not make a sequence of unavailable reports equivalent to a network outage. With the previously identified first-failure budgets of ten and eight header reports, the first nonpositive minima need four runs in 2025 and three in 2026. These two diagnostics were known before the expansion.

## When is it safe to simplify?

The sum of separate lead minima is a **lower bound** on common worst gain. It allows mutually incompatible failures. The loss from adding all singleton damages is an approximation. Take the feasible mask selected by that approximation and replay the actual fallback paths. This gives an **upper bound**. If the lower bound exceeds the required margin, pass. If the upper bound is at most the margin, fail. Otherwise these bounds leave the decision open. Another certificate may suffice. Here we compute the exact answer in every case.

| Eligible-order Kp profiles | Decisions | Pass by bound | Fail by replay | Open | Separate rule wrong | Additive rule wrong |
|---|---:|---:|---:|---:|---:|---:|
| Positive gain, one run | 54 | 54 | 0 | 0 | 0 | 0 |
| Positive gain, all run limits | 270 | 95 | 87 | 88 | 39 | 77 |
| Margins 0, 0.25, 0.50, all run limits | 810 | 165 | 422 | 223 | 89 | 242 |

The rows are nested. The 270 profiles cross two periods, three clocks, three backup depths, three budgets (1%, 5%, 10%) and five limits (one to four runs and unrestricted). The 810 decisions reuse outcomes. Counts are neither independent trials nor failure probabilities. This bounds diagnostic was computed after inspecting the grid. A positive decision only certifies the specified score on the fixed archive. For example, the nominal header comparison in 2025 has a pointwise 28-day interval that spans zero and too few 56-day blocks under the portable rule.

The [criterion for adding entire runs](INTERVALS.md) requires connected nonzero interactions at the chosen budget. It holds for all 36 eligible Kp comparison and policy panels, but fails for 12 of the 18 scheduled panels after introducing clock gaps. A policy using missing history can also fail it. The generic solver then tracks earlier failures explicitly. No claim is made that dynamic programming or scheduling is new.

## Does a better certificate select a better policy?

Use a common fixed calibrated reference for this separate exercise because changing the backup rule can change the matched comparator. The [selection rule](CHOICE.md) uses eligible labels before the 5 December 2025 embargo and selects a policy or keeps the reference. Evaluate each choice on the later calendar under the same fractional cap and run limit. Forecast parameters are fixed. The design used previously inspected periods.

| Selector | Keep reference / 135 | Later negative worst gain | Later clears margin | Mean gap to best later policy |
|---|---:|---:|---:|---:|
| Shared | 75 | 12 | 29 | 0.0096 |
| Per lead | 84 | 7 | 29 | 0.0122 |
| Add single losses | 9 | 78 | 28 | 0.3117 |

The shared selector changes 23 per-lead choices, doing better in four cases and worse in 19. Fewer but larger improvements reduce the mean gap under equal profile weights. There is no consistent selection advantage over separate optimization. The later oracle is diagnostic and includes doing nothing. Comparisons with it cannot be used to set the rule.

## Two limits on extrapolation

* **Radio flux.** On 981 US issue dates with all three leads, compare a fixed direction rule to persistence. Under permanent removal of up to 98 releases the one-run minimum saves 0.745 solar flux units, four runs save 0.578 and unrestricted losses save 0.078. Separate unrestricted minima give −0.135. The sign discrepancy disappears with a four-run limit. The 1,721 nonlocal terms in the permanent panel involve access to older forecasts. A pure list of backups cannot represent that mechanism.
* **Great Britain peak demand.** Across 1,461 daily publications and leads +2 to +13, 17,484 of 17,532 uses are verified. Four incomplete peak days account for 48 missing scores. The protected lagged service stays available. The normal saving is 56.30 MW. With a single run of at most 14 lost batches, separate lead minima give −0.64 MW. A common run cannot reduce the saving below +10.95 MW. The latter is attained on 9–22 December 2023. Individual lead minima start on seven distinct dates. This is a comparison of archive policies using the same fixed historical records as the benchmark.

**The demand example moves.** In a [post hoc check](DEMAND.md) removing any one issue year changes the sign of the shared minimum at 14 files. With fewer uses, that count is a larger fraction of scored issues. The full single-run grid gives disagreements at caps 14–16. Dropping 2022, 2023, 2024 or 2025 shifts them to 11–12, 13, 13 or 12–13 respectively. At ten files, about 1% of the remaining issue dates rounded down, both rules pass all four deletions. Equal-lead and pooled scores coincide here because the verified counts match. The discrepancy mechanism recurs, but a specific tolerance does not transfer.

## Inspect the evidence

* [All minima](results/grid/curves.csv), [masks and rosters](results/grid/witnesses.json), [bounds](results/grid/gates.csv), [structure](results/grid/structure.csv) and [chronological choices](results/grid/transfer.csv). Each CSV key indexes a list of zero-based masks in the order shared, additive and one per lead. Roster keys join task, sample, period and clock with slashes. Rates labelled probe are the two known budget diagnostics.
* [Demand grid](results/domains/demand.csv), [every single-run cap](results/domains/one_run.csv) and [lead attribution](results/domains/leads.csv). Portable reports for [Kp](results/domains/kp2.json) and [demand](results/domains/gb1.json) use a precision of 1e-8 per gain. Kp probabilities in the portable CSV are formatted to 12 decimal places before sealing to avoid platform-dependent last-bit differences. The Kp research grid uses 1e-11 before multiplying by 1,000. MAE is unscaled.
* [Checks](check_grid.py) replay the original service for the common, additive and individual masks, reverse the calendar, switch recurrences where applicable, rebuild the 405 choices and compare 56 unrestricted cases with linked results. [Demand verification](verify_demand.py) uses a separate reverse recurrence on the issued forecasts and replays all 15 optima. All tests are internal.

**Contains BMRS data © Elexon Limited copyright and database right 2026.** [Licence for use of BMRS data](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain this acknowledgement, licence link and requirement in onward distributions.
