# When can an intact ranking leave out a winner?

From the checkout or the extracted comparison kit, use Python 3.11 and NumPy 2.2.6. Give a new output directory.

~~~sh
python experiments/certify/rosters/run.py shortlist-check
~~~

This retrospective check uses the [existing grid](../options/tables/grid/summary.csv). The reviewer had reported the overall counts. The [scope](PLAN.md) and [local timestamp and digest](FREEZE.txt) precede our new diagnostics. There is no new holdout.

## What is counted?

For each window and scoring rule, remove a candidate only if a fixed rival beats it strictly on **every** allowed common outage. Call the number left K. Compare with the first K services by intact utility, breaking ties by ascending model ID. Loss on a list equals the highest eligible score minus the highest retained score, using that same list for everyone. Report the maximum over all lists including intact. A tie for best is sufficient.

The shared set keeps every possible winner by construction. It can also retain services that never win. K depends on the outcomes. The comparison asks whether a simpler ranking with the same number of places ever loses **in that window**. See the separate [transfer study](../replay/README.md) for selection before a later window.

| Validation cap | Original Top-K | Exclude Base | Common cutoff | Force Base |
|---|---:|---:|---:|---:|
| 1% | 10/16 | 5/16 | 0/16 | 9/16 |
| 5% | 0/16 | 0/16 | 0/16 | 5/16 |
| 10% | 1/16 | 0/16 | 0/16 | 5/16 |

Each entry counts cells with positive loss. The 16 cells reuse two windows, two groupings, two timing rules and two severity weights. Every window allows up to 5% of its files to disappear in at most two runs. The first column controls validation alarms, not missing files. Utility is 48 times timely hits minus false target hours, with another 48 per strong hit under Uplus. These equivalent hours do not measure staff time.

- **original**. Six services. In 13 cells the sets differ. Eleven have positive loss. In nine of the eleven saved worst lists Base wins. Different maximizing lists may exist.
- **no_base**. Remove Base from contention but keep its terminal probability. Recompute the best score and K on five services. Five losses remain (two in 2025, three in partial 2026), all under first-bin scoring at 1%. K changes in 27 cells. Three positive cases keep the original K.
- **common_cut**. Apply Base's 2024 cutoff to all six services separately at each lead. Every K changes. In 36 cells only Base remains. At the nominal 1% cap, realized validation negative alarm fractions span 0.98% to 12.70%. This diagnostic changes alarm rates, so zero loss cannot establish a better calibration policy.
- **force_base**. Keep the original K and reserve one place for Base, filling the rest by intact score. In 19 cells a possible winner is missed.

## Follow one witness

Filter [cells.csv](tables/cells.csv) to original, continuous-first-1, 2026 and U. The intact top three are Residual, Tree and MLP. Replace MLP with Base to obtain the shared set. Removing files 210–211 and 362–363 gives Base −51 and Tree −63. The intact leaders miss the best score by 12 equivalent hours. File IDs are zero-based within the [window](../shared/calendar.csv). Base is called fallback. A zero-loss row records intact as one attaining list.

[Summary by validation cap](tables/summary.csv) · [Realized validation fractions by lead](tables/validation.csv)

## Exact check

For an omitted challenger, its best margin against the whole list is at most the smallest of its pairwise maximum margins against each member. Only omitted members of the shared set can be needed, since a maximizer always belongs to that set. Replaying legal pair endpoints gives a lower bound. If the bounds disagree, scan files in order while tracking the full vector of challenger margins to all selected rivals. Charge each local term when its last file is reached. States with equal margin vectors, live file bits and run counts have identical continuations except for budget. Retain the prefix with fewest deletions. After a second run closes no further deletion is legal. Every prefix can terminate with all remaining files present.

The code uses the released scoring tables and pair optimizer, independently implements the set comparison, checks all 720 original pair intervals, replays every reported witness and matches three reference CSVs. The vector search is specific to this small roster.
