# Results and counterexamples

All effects concern fixed historical records. Positive numbers mean a reduction in error, except for the selector **cost** contrasts where negative favors the named selector. The shock sets are hypothetical and adverse. We make no estimate of outage frequency, subscriber delays or predictive skill on future periods.

## One field can be enough

The five solar records compare the same direction rule against the contemporaneous reading. The first columns below give the smallest number of decision-day misses at which strictly lower mean absolute error is no longer guaranteed on complete triples. Anonymous bins contain paired losses at each lead. Exact date, target plus lead on this schedule, and selected file ID give the **same entire curve**. The same is true of sorted positive release totals when only the worst-case envelope is requested.

| Panel | Files | Month | ISO week | Month + reading | Date | Permanent history loss | Sum of permanent singles only |
|---|---:|---:|---:|---:|---:|---:|---:|
| US 1996–2012 | 6,072 | 234 | 242 | 264 | 266 | 248 | 211 |
| Belgium Jun 2001–2012 | 3,356 | 101 | 104 | 114 | 114 | 117 | 96 |
| Belgium 2013–Sep 2026 | 4,574 | 250 | 260 | 289 | 292 | 288 | 240 |
| US 2015–Dec 2022 | 2,880 | 79 | 81 | 90 | 92 | 66 | 59 |
| US 2024–Sep 2026 | 981 | 107 | 114 | 130 | 131 | 113 | 101 |

The last two columns are follow-ups. Earlier readings can enter the rule at a later decision, so the first lost file can already affect future predictions. Summing isolated effects understates the erasure count in all five panels. The shift from decision-day to permanent loss can go in either direction. **None of the six fixed budget rates changes this solar decision** across the date, permanent and singles calculations on either the triple or full roster. On full calendars the earlier US 2015–22 transient threshold is 91, with permanent threshold 66. The two rosters and denominators are kept separate.

## The same single failures can conceal a switch

The external transfer uses 1,461 Great Britain publications over 2022–25. The +2 through +13 service has 17,532 scheduled uses and 17,484 verified uses. Four incomplete peak days preclude 48 scores. Of all 17,532 old and new prediction pairs, 566 are equal. When no publication is withheld, using the latest forecast lowers MAE by 56.30 MW relative to the protected lagged service. T and P then deliver the same value. Every single deletion has the same effect under T (back by tomorrow) and P (gone permanently).

| Assumption for the replacement feed | First erasure | Worst gain at 5% | Worst gain at 10% |
|---|---:|---:|---:|
| T, protected lagged comparison | 216 | +28.01 | +11.90 |
| P, protected lagged comparison | 17 | −175.92 | −372.68 |
| Permanent, lagged comparator loses the same publications | 670 | +42.92 | +34.65 |

Erasure is a stress threshold. At 5% independent permanent failure probability the expected gain against the protected reference is **+53.05 MW**. Under the transient assumption retaining only monthly paired gains moves the threshold from 216 to 75. In this domain the 10% grid point therefore changes the conclusion. This did not occur at the fixed rates in the five primary solar comparisons.

**What drives 17?** The adverse run extends from 27 December 2023 through 12 January 2024. Emergency substitution accounts for 964,588 of the 1,014,762 MW summed extra absolute error. With the 28-day reserve the threshold is 19. With extra insurance that switches back to the protected comparison only upon exhausting the archive it is 51. A single isolated loss cannot distinguish T and P on this roster. Prohibiting adjacent losses gives 239 for both T and P.

**Can it happen without an emergency forecast?** In a follow-up take +2 to +12 and allow at most two consecutive misses. Every use retains at least one actual archived forecast. The same 146 deliberately chosen dates at a 10% budget yield +19.18 MW under T and −4.94 MW under P. T's worst possible gain is still +12.23 MW. Erasure requires 218 vs 129 batches. The opposition holds for three of four individual years and after omitting any one year, using a new worst P set within each split. The 2023 P minimum is **+11.28 MW**. The pooled witness remains a conflict under any common nonnegative completion of missing peaks. See `years/same_loss.csv` and `checks/unknown_peaks.csv`. At 5% the capped, no-emergency contrast has two positive signs. No budget or run cap was estimated from delivery.

**When does a dated forecast table suffice?** The union of the newest and previous forecasts and protected pre-period history recovers all 19,070 reached issue-target values for +2 through +13. On the +2, +7, +13 roster it recovers 8,841 of 19,045. The real archive and two alternate completions agree for every single lost batch. Replacing hidden values with the last available retained forecast changes 1,453 named two-loss responses, but leaves the first erasure at 20. A guarded seasonal completion changes 1,459 pair responses and moves erasure to 17. This demonstrates missing information under a specified summary, not a range over plausible service quality.

## Does this improve model selection?

Twelve quarterly choices in 2023–25 use validation data ending 21 days before each quarter. Ordinary MAE selects the newest predictions on all leads every time. With 5% or more, the permanent-loss selector always selects the protected earlier forecast. The latter raises ordinary error by 53.63 MW. At 5% it reduces quarterly worst error by just 0.92 MW and loses to the fixed midpoint on the same objective. At 10% the reduction is 158.53 MW, identical to simply retaining the old service. This is a trade-off, with no demonstrated advantage over all fixed options.

| Allowed rate | Quarters differing | P selector minus ordinary selector on P worst MAE | Paired range on the same losses, MW |
|---|---:|---:|---:|
| 0% | 0 | 0 | 0 |
| 1% | 10 | +3.58 | +3.58 |
| 5% | 12 | −0.92 | [−0.92, +71.13] |
| 10% | 12 | −158.53 | [−158.53, +98.56] |
| 25% | 12 | −577.00 | [−577.00, +134.55] |
| 100% | 12 | −1,600.20 | [−1,600.20, +151.11] |

The 1% test budget rounds to zero each quarter. Removing a year changes the sign at 5%. The simultaneous centered quarter-sign sensitivity spans zero at 1%, 5% and 10%, with a 401.12 MW radius across six rates. The extreme 100% case contributes to its scale. These are dependent quarters and an exploratory sensitivity, not an inferential confidence statement. Reusing the three January decisions for whole years gives −141.57 MW at 5%. Compare every fixed rule, rate and selector in `primary/selection.csv` and `mechanisms/annual_choice.csv`.

## Boundaries of the evidence

The solar outcomes, earlier model choices and archive results were known before this study. The GB primary comparison was specified before computing external errors. The chronology and checks are in [the guide](README.md). Evaluating these records does not identify the actual service contract, the distribution of missing releases, or a universal replacement policy.

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain this notice and pass on the requirement. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [source](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/). [All credits](RIGHTS.md).
