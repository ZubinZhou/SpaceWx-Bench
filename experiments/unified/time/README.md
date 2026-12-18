# Does a strict ranking survive changes in time coverage?

[Design](DESIGN.md) · [Original scores](../scope/README.md) · [Source locks](../decision/README.md) · [Summary](out/summary.csv) · [Pairs](out/blocks.csv) · [Block omissions](out/delete.csv)

A service can win for every allowed outage on the original dates and lose that guarantee when the mix of dates changes. We hold the file calendar, thresholds and forecasts fixed. For each pair we reweight days together and solve again for the most adverse common file list in both directions. The budget remains 5% of files in at most two runs.

| Task and score | Original strict | Still strict after each omission | At least 95% retention at 27 days | At least 95% at all three lengths |
|---|---:|---:|---:|---:|
| T1 timely hits | 28/110 | 11 | 0 | 0 |
| T1 Brier | 39/110 | 27 | 3 | 3 |
| T1 utility | 50/110 | 26 | 2 | 2 |
| T2 flare days hit | 0/12 | — | — | — |
| T2 Brier | 8/12 | 6 | 1 | 1 |
| T3 MAE | 5/6 | 5 | 2 | 2 |
| T3 MSE | 2/6 | 2 | 1 | 1 |

For T1, 4 of the 15 extra strict hit comparisons gained over independent ranges survive every omission. No original strict hit order exceeds 816 of 999 draws at 27 days. In the 2026 window Linear over Tabular on hits survives 291 draws and the opposite Brier order survives 554. For T2 only 22 verified days are positive. Its one Brier comparison passing all lengths favors MLP over Boost in the 2026 window. T3 Trend over Persistence clears the screen for both losses. Trend over Midpoint on MAE survives 948 of 999 at 27 days, close to the cutoff of 950. Treat frequencies near the cutoff as uncertain.

## Reading the counts

We take 999 draws of paired circular moving blocks per length (27, 7, 54 days). Starts are uniform over calendar days in each observed window. The final draw of days is trimmed to the original length. An event belongs to its onset date, a T1 forecast loss or false alarm to its target date, T2 updates to the verified day and T3 leads to the issue day. The calendar includes empty days. These weights preserve the original file links even when a day occurs twice. A repeated file still costs one deletion. Mean losses use the weighted number of calls. The separate omission check gives zero weight to one consecutive 27-day bin at a time starting on the first date and includes the final short bin.

In blocks.csv, a is the original winner for a strict pair. Ambiguous pairs retain the source order. Counts report intact wins and ties, strict wins for each side and zero lower endpoints for a. Quantiles describe the minimum signed advantage of a over b, with losses negated. In summary.csv, intact27 screens intact signs among the original strict subset. The added rows restrict to leads that required shared outages. These are conditional sensitivity summaries. The endpoints give finite-calendar guarantees. The frequencies have no simultaneous confidence interpretation. Storms can span blocks, circular resampling joins window edges, the number of long blocks is small and these years have been inspected before. No deployment frequencies or new independent years are inferred.

## Can a fixed rule use the shortlist?

[Actions](out/actions.csv) · [Paired comparisons](out/paired.csv) · [Endpoint lists](out/witness.csv) · [Source perturbations](out/source.csv) · [Membership](out/membership.csv)

Use the original eleven T1 services and [annual locks](../decision/out/rosters.csv) effective February 1. Compare source utility 48H−F (one hit offsets 48 false hours) and worst regret against those eleven. Also vote separately at each call after resolving its file. The source utility winner breaks a tie. All thresholds are unchanged. An empty outage is admissible, so no service can strictly dominate an intact winner. Selecting by intact utility within the shared list must reproduce the full-pool winner under the same tie rule. Selecting the smallest worst regret also retains a global minimizer, since a strictly dominated service has larger worst regret than its dominator. Both choices here select Text. Voting can change the action.

| Target window | List size | Text worst regret | List vote worst regret | All eleven vote worst regret | List vote minus Text, intact | List vote minus Text, common range |
|---|---:|---:|---:|---:|---:|---|
| Feb–Dec 2025 | 7 | 186 | 477 | 498 | −114 | [−477, 72] |
| Feb–Sep 2026 | 4 | 357 | 264 | 126 | +111 | [−54, 219] |

The equal-size intact and shared lists coincide at both locks. The 2025 source shares data with calibration. The main test excludes January 2026 and starts with the first eligible two-lead target on February 3. In that window the list vote trails the full vote by 66–201 equivalent hours across all allowed outages. In 2025 the difference spans −108 to +186. This gives no consistent case for voting with a reduced list. The full vote also costs more services. Neither rule was tuned for equal alarm frequencies.

In actions.csv regret is the best individual utility minus the action utility, so the intact gap can be negative for a vote. Worst maximizes that gap on one common file list. Oracle_worst is the previous hindsight list bound and does not describe a fixed action. The archive replay deletes unmatched timestamps and is a separate scenario. In paired.csv quantiles and wins refer to intact utility differences. Strict wins and losses require the sign on every allowed outage. Decode witness indices against the full block in [the decision calendar](../decision/out/calendar.csv).

When only 2025 source days are reweighted in 27-day blocks, the shared set reproduces the original four members in 34 of 999 draws. Its median size is six. It equals the same-size intact list in 756 draws. Source.csv keeps the later window unchanged and reports how the selected service fares there. The two source lists can differ while selecting the same individual. Reusing a single later window does not yield 999 independent tests. T2 and T3 lack corresponding annual locks with a verified label cutoff.

## Rebuild

In the full repository use Python 3.11, NumPy 2.2.6 and either GCC on Linux or an x64 MSVC tools shell. Choose a fresh directory.

~~~sh
python experiments/unified/time/run_all.py rebuilt-time
~~~

The solver increments a local score when removing the next file, conditional on the preceding suffix. After two runs it can only extend the last one without crossing a gap. All original pair endpoints are checked against the earlier study. A forward solver and local replay check both directions under one nonconstant weight vector. The script compares all eight output files byte for byte.
