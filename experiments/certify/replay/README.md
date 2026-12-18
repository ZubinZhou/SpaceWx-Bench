# When can a backup change the shortlist?

Use Python 3.11 and NumPy 2.2.6 from the repository or extracted comparison kit. Supply a new output directory.

~~~sh
python experiments/certify/replay/run.py archive-check
~~~

The command checks the [plan](PLAN.md) against its [digest](FREEZE.txt), rebuilds nine CSVs, and compares them with the reference files. The reviewer had already explored these archives. This is a retrospective audit, with no new observations or delivery logs.

## One list, two backup policies

A missing IEM copy of a scheduled NOAA bulletin may reflect archiving, matching or revision. We use only scheduled slots in this stress test. The eligible NOAA calendars have 27 of 662 slots absent from IEM in 2025 and 5 of 542 in partial 2026. They span nine and four runs respectively. The IEM-only 2025 slot is not deleted from NOAA.

Align each 272-day slice of the 333-day source span by UTC day and half-day to the target span. Ignore absent target files. These 62 overlapping stress lists and the intact case are a separate finite family, outside the two-run protocol. All forecasts here use the six frozen service rules. Annual upstream forecasts update. Service thresholds are fixed on 2024 negatives. U = 48H − F counts timely hits H and false target hours F, merging both leads. Higher is better.

| Timing | Backups | Independent minimum bound | Shared minimum | Shared list |
|---|---|---:|---:|---|
| Any eligible bin | Bypass | −126 | −21 | Hinge, Residual |
| Any eligible bin | Keep | −75 | +18 | Residual |
| First bin | Bypass | −126 | −21 | Base, Hinge, MLP, Residual |
| First bin | Keep | −138 | +18 | Base, MLP, Residual |

Differences are Residual minus Hinge. The negative bypass gap occurs once. At offset 18 the gap goes from −21 to +27 on the **same** list. With backups, the minimum of +18 occurs at offset 11. Strict dominance requires more than 69 hours per hit with bypass and more than 39 with backups under both timing rules. [All offsets](tables/gaps.csv) · [Four comparisons](tables/mechanism.csv)

For the 19 April 2026 06 UTC target, the 24-hour forecast loses the 18 April 00:30 bulletin. With the previous 12:30 bulletin only Residual crosses its threshold. The 48-hour call has no eligible primary. [Trace](tables/trace.csv)

Keep the continuous events and all false hours fixed. In turn, remove hit credit for events in each group separated by at least 24 quiet hours. In 20 of 27 omissions under either rule there is still a negative-to-positive switch on some list and Hinge leaves the shared set with Residual guaranteed ahead. Removing the 18–19 April group gives −21 under both policies at offset 18. Other lists can still switch, but both sets keep Hinge. The robustness requirement fails. [All omissions](tables/omissions.csv)

## Does screening help in a later window?

Freeze the 2025 sets over all 333 circular day shifts plus intact. Wrapping can split a run. Use backups throughout. A service is removed only if a fixed rival beats it strictly. Compare the independent set, the shared set, the same number of intact leaders, the intact winner, the service with best minimum and Base. Ties in score sorting use ascending model ID. Evaluate on three distinct paths in partial 2026.

- **delete26** removes only the five NOAA slots unmatched in IEM, retaining NOAA values.
- **iem26** uses IEM version values and clocks on the same targets. It is a second archive view.
- **stress26** reuses the 63 simulations above. Rows are dependent. Counts do not estimate outage probabilities.

Loss equals the highest score across all services minus the highest score in a frozen set. This measures omission risk, allowing an oracle to choose within the set. It is not the loss from deploying a specific service.

| Timing | Independent → shared | Intact Top-K | Loss on deletion / IEM / worst simulation for shared and Top-K |
|---|---|---|---|
| Any | Base, MLP, Residual → Base, Residual | Base, Residual | 0 / 0 / 0 |
| First | Base → Base | Base | 129 / 132 / 174 |

Residual excludes MLP with at least 51 equivalent hours on the 2025 shifts. Under any-bin scoring the intact champion alone already retains the later best score throughout. Under first-bin scoring every strategy misses the best score on 62 of 63 simulations. There is no additional selection gain over matched Top-K. The Base ID is fallback. Offsets start at 0, with −1 for intact on shifted calendars. For single paths offset 0 labels the path itself.

[Exclusion witness](tables/exclusions.csv) · [Method summary](tables/transfer.csv) · [Loss by path](tables/losses.csv) · [Scores](tables/scores.csv) · [File indices](tables/masks.csv) · [Calendar](../../choice/data/clocks.csv)
