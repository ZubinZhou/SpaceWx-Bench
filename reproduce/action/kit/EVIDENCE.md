# What has to be linked?

One comparison fixes a decision time and a schedule. The difference is old loss minus updated loss unless the table names a different order. Preserve the method or backup that would have supplied a prediction without the update. Preserve shared identities when a single file or outcome determines several scores.

1. **A fixed accuracy comparison** with known outcomes can be evaluated by paired losses. If the question is which outputs can disappear together, retain the link to the file.
2. **A fixed equal-weight service** with identical fallback in both arms needs only the number of scheduled uses, the initial sum and the ordered positive sums of exposed files. For a budget k, subtract the k largest positive file totals and divide by all scheduled uses. Keeping zero-contribution uses in the denominator matters. One can recover the positive totals by differencing adjacent worst gains times the denominator. The profile cannot support arbitrary new weights or replacement rules.
3. **A file whose loss exposes an earlier issue** requires replaying the version choice, rather than cancelling a gain. The bulletin adapter reselects on the preserved candidate list.
4. **An uncertain verification** must take one value across all its uses. For paired squared errors with a scalar target, sum each target's linear coefficients before choosing the least favorable endpoint.

### Reconstruct the example in the first figure

`two-reports.csv` has gains (3, −1) and (−1, 3). The initial total is 4. With one late file the recorded links can lose 2. Pair the near and far values differently and a single late file can lose 6. Both histories still score four uses. The worst means are +0.5 and −0.5. This construction changes only the pairing across leads. It cannot change a model, its labels or its underlying paired errors at any lead.

### Which forecasts are being compared?

H fits recent readings and availability flags. The augmented H adds a forecast field from the same report. G fixes the reading coefficient at one. The published forecast, midpoint, augmented models and a fixed direction rule are also compared to the reading. On the recent 21-hour schedule the reading scores 7.71 and the published forecast 8.19 in mean absolute error. The same forecast as a feature lowers H from 9.74 to 8.52. This is positive incremental value for that model, with the standalone choice unresolved. These are historical paired comparisons.

| Panel | Scheduled uses | Exposed files | First whole / selective / separate erasure | Fully linked three-lead subset | First linked / anonymous erasure |
|---|---:|---:|---:|---:|---:|
| Recent, both archive and printed clocks required | 3,012 | 985 | 220 / 216 / 193 | 981 files | 220 / 196 |
| Earlier, printed clock simulation | 8,760 | 2,883 | 365 / 350 / 303 | 2,880 files | 365 / 310 |

The two sets of counts answer different questions. The left test includes edge files. Whole loses all uses on a file. Selective permits a subset at the same file budget. Separate gives that budget independently to each lead. The right test keeps complete exposed files and requires exactly three losses per missed report. Only the mapping of paired losses across leads within each month can change. It is a test of what an anonymous export identifies. It does not propose changing issues, dates or labels in an actual forecast system.

The service threshold asks when even a tie becomes possible. The older ten-comparison problem asks for simultaneous reversals, with a different denominator and an explicitly unstable 50 percent example. Do not substitute one test for the other.

### Evidence map

All CSV names below are in `Action-tables.zip` under `results/` unless prefixed by a path. The report `complete.json` hashes every study result, including those recomputed only by numerical replay. Its 48 accompanying files are an exact subset. In replay, the full action output is under `rerun/action/`. The earlier checks and study are under `rerun/base/`. The same layout uses `out/` for audit mode, without the new refit directory.

| Paper or decision | Records | Independent check or limit |
|---|---|---|
| Figure 1, Tables 2–3 and Eq. 1 | `gains.csv`, `daily.csv`, `curves.csv`, `gains-56.csv` | `quick.py` reconstructs the recent ledger in integer units from numerical inputs. `evidence.py` compares all 13,776 recent full and monthly curve positions. |
| Figure 2 and Appendix A | `links.csv`, `month.csv`, `matching/` in the output | `verify_matching.py` checks assignments, group membership, budget and the optimum by dynamic programming. `exercise.py` enumerates 1,467 small panels. Replay checks all 33,922 monthly positions. |
| Figure 3, Table 7 and timing | `gains.csv`, `leave-block.csv`, `forecasts/folds.csv`, `clock-impact.csv` | 11 target years, including partial years. The 230 primary omissions are part of 577 checks including a printed-time control and a second opening-block convention. Some partitions coincide. |
| Whole-file bands | `gains-28.csv`, `gains-56.csv`, `certificate-28.csv`, `certificate-56.csv` and their `within-` counterparts | Pooled gains and the cancellation gaps have 42-comparison families. Sufficient lower margins at a fixed file fraction use a separate 105-position grid. These are conditional sensitivity bands. No interval for the exact first erasing count is claimed. |
| Stronger reversal question | `all-ten.csv`, `all-ten-cells.csv`, `all-ten-bands-*.csv`, earlier `base/timing/size/` | All eleven individual years fail to reproduce the recent pooled half-size distinction. Both original margin bands include zero. Integer optimization bounds measure a different uncertainty. |
| Tables 4, 5, 8 and Figure 4 | `choices/d2.csv`, `d2-years.csv`, `d2-periods.csv`, `d2-gate*.csv`, `d2-fixed*.csv` | `selection.py` reads loss arrays and checks 6,624 choices. Validation through Y−2 selects the next input and learner before year Y. Pooled scores use the same 130,408 test targets in 1981–2025. The coverage split uses 147,800 targets in 1975–2025. The partial 2026 result is separate. |
| Table 6 and delivery | `third.csv`, `third-ledger.csv`, `third-matches.csv`, `channel-ranges.csv`, `matched.csv`, `confirmation.csv` | 738 mirror records, 721 content matches and 319 original versions. For D6 three independent captures by the relevant deadline do not identify receipt. Even assuming those reports arrived, at least 62 more favorable confirmations would be needed to certify a positive gain. |
| Policy and independent entry | `choices/d6.csv`, `d6-policies.csv`, `participant/capped/result.json` | Neither recent feedback source gives an advantage after initialization. The example entrant has identical erasure thresholds under all three rules. |
| D1, D3, D4 and D5 | `base/legacy/article.json`, `base/claims.json`, `base/timing/matched/` | [Earlier evidence map](https://github.com/ZubinZhou/SpaceWx-Bench/blob/c5e5ed174986b172807bd60571cfe58f1da08859/reproduce/audit/kit/EVIDENCE.md). The numerical replay restores the specified sampling families from the original block losses and counts. A new forecast or new input history can require source observations. |

### Scope of the automated checks

The package verifies both nested archives and the exact common `data/inputs.zip`. The numerical replay fits the action study by exact covariance calculations. A second implementation using least squares checks 118,272 forecasts over 336 fits. The earlier replay recomputes the four-task intervals, file tests and linked results. See the [methods and information sets](https://github.com/ZubinZhou/SpaceWx-Bench/blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/METHODS.md), [findings](https://github.com/ZubinZhou/SpaceWx-Bench/blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/RESULTS.md) and [recorded correction](https://github.com/ZubinZhou/SpaceWx-Bench/blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/ERRATUM.md). The earlier direction and weighting comparisons remain separate.

`claims.py` constructs all 28 numerical rows in Tables 2–8 from evidence and checks selected statements and caveats, including four inherited case studies. It also checks 45 unchanged source files against the preceding release. The preceding modules run on their own paper versions. The earlier six-task checks cover 25 groups. The next release checks 11 in audit mode and five additional groups on numerical replay. They do not certify the wording of the current paper. The current check includes 36 deliberate in-memory changes. The checks cannot establish scientific novelty or replace reading the argument.

`plots.py` is optional. For the four new vector figures, extract `Action-tables.zip` to `records` and run `python -IB plots.py records/results figures` in a separate environment with ReportLab 5.0.1 and Matplotlib 3.9.4 or compatible versions. Exact PDF bytes can depend on the fonts and packages. The source ZIP already includes the figures. For independent layout checks run `python -IB check_review_pdf.py main.pdf` with PyMuPDF 1.26.5. Exit 1 flags an issue, 2 flags the pending or example byline, and 0 means the mechanical checks passed. Authors must review the actual byline and disclosures.

Analyses use common data and some common preprocessing even where algorithms differ. Later questions were informed by prior results. No prospective data, named receiver delivery or author-independent replication is claimed.
