# Can a late report inform a later decision?

The answer changes a reproducibility detail and six individual year classifications. The pooled conclusion holds under both conventions.

**Clarification of the first transfer paper.** The 2015–22 US control (N15) and the 2024–September 2026 US control (N24) both allow a report to enter history after missing its own deadline, once its recorded clocks permit. Appendix B of the first transfer paper and the original methods explicitly mention N24. The rule for both is in the original [forecast seal](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/seal.json), [implementation](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/forecast.py) and frozen issue rows. All earlier results stand.

An independent SQL calculation initially applied permanent exclusion to N15. That reading gives 0.23014 instead of 0.23271 sfu. It changes 23 active predictions and the status of 2018 while leaving the pooled erasing counts at 92 and 79. The [plan](PLAN.md) and [dated record](recorded.json) disclose what was known before the two-policy diagnostic.

## One decision, two histories

The current pair must be eligible by its own deadline. A missing pair sends both methods to a common backup. For the reading used in the trend and the reading used for backup, we compare the following.

* `expire` keeps the latest edition eligible at each prior report's original deadline.
* `asof` keeps the latest edition of that earlier report eligible by the current decision. A report that was still missing at its own deadline can now contribute.

For example, a US report dated 2 March 2015 has a recorded minute ending at 23:30:59 UTC. It misses the 23 UTC decision. For 3 March an allowed history can use its reading of 130 sfu, while a history restricted to reports on time cannot. Neither calculation gives the earlier decision this reading. The separate stress test of a hypothetical failure at the current decision always holds subsequent history fixed.

Both rules require the frozen field, date and status checks. N96 excluded out-of-window reports at intake. Its equality here provides no test of those absent values. The original Belgian rules restrict history to on-time admissions. No historical receipt log is available. We did not update the primary clocks, any fitted model or the original uncertainty bands.

## Results on the frozen dates

Every gain is the average reduction in absolute error, in sfu, from the direction rule compared with using the reading. It includes all scored uses. The integer pairs are the first counts of lost reports that can erase a positive gain on complete three-step files, with the original links and with only calendar year-month. The programs also compute the count after retaining the reading.

| Panel | Original history | Gain, expire | Gain, as of | Counts, expire | Counts, as of | Active predictions changed |
|---|---|---:|---:|---:|---:|---:|
| US 1996–2012 | Expire | 0.46408 | 0.46408 | 266 / 234 | 266 / 234 | 0 |
| Belgium June 2001–2012 | Expire | 0.32605 | 0.30947 | 114 / 101 | 100 / 88 | 864 |
| Belgium 2013–September 2026 | Expire | 0.49934 | 0.49515 | 292 / 250 | 278 / 240 | 582 |
| US 2015–29 December 2022 | As of | 0.23014 | 0.23271 | 92 / 79 | 92 / 79 | 23 |
| US 2024–September 2026 | As of | 0.97859 | 0.96315 | 133 / 108 | 131 / 107 | 34 |

* All five whole periods and each side of the three comparisons restricted to identical target triples show a gap under both rules.
* The original assignments produce gaps in 30 of the 48 full decision years counted by panel. Applying expiry throughout yields 31, and allowing later eligibility yields 29. The overlap is 27. The gap disappears in B01 2004 and 2007, B13 2017 and N15 2018. It appears in B01 2011 and B13 2016. The other 15 have five ties and ten nonpositive starting gains under either rule. No decisions were tuned by year.
* Substituting the most recent eligible US split products changes the direction gain by −0.38164 and −0.38562 sfu, respectively (3,012 uses). Both sides of each comparison share one history rule. See the [product qualifications](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/RESULTS.md) before interpreting a difference.

## Reproduce from the complete archive

Both `check.py` modes run this test. To run just the history comparison, use CPython 3.11 with its standard SQLite library supporting window functions (3.25 or newer). Use new output paths.

```sh
python -IBS history.py SpaceWx-Bench-Transfer.zip Transfer-tables.zip comparison
python -IBS check_history.py comparison audit-history.json
```

The two ZIPs are the unchanged [study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/SpaceWx-Bench-Transfer.zip) and [tables](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Transfer-tables.zip). To run outside the complete package, keep `history.py`, `issue.sql`, `score.sql`, `check_history.py`, `recorded.json` and `PLAN.md` together with [source credits](SOURCES.md) and the [code license](LICENSE). Preserve the downloaded bytes, including line endings in the hashed records.

Python and SQLite independently build the schedule, choose prior versions, issue predictions, score and compute erasing counts. They read the same extracted events. The main paper has a separate raw-message check. The label archive member is blocked before the six original issuance hashes and both implementations agree. The total of 122,346 rows includes both rules and the split substitution. It counts repeated uses. The 354 erasing counts cover 118 samples each under three levels of retained information.

* `summary.csv` gives the two results per panel. `sealed=1` marks the original rule. Fields prefixed by `changed_` count positions at which the two histories differ and repeat on both rows. A different prior version can give the same reading. A different backup is used only on inactive rows, where it cancels in the paired gain.
* `years.csv` lists all full decision years. `shared.csv` contains both sides of each pair of archives. `product.csv` includes each step and the pooled step code 0. Fields ending in `2` are signed sums in half-sfu. The loss contrast is experimental and conditional on the recorded versions.
* On Windows and Linux the SHA-256 of `verification.json` is `bf32143eb621f75af9f69bdc8ee4b83d649c32492f604412385f3510c4ff943e`. The second program verifies the tables, ten rejection checks and two timed examples. The resulting SHA-256 is `5b33e6d7f4a98dce9f3ca117a7f3472f1bdcb5f158b110ccfad65118d3223f07`.

For scientific use with attribution. Sources include NOAA, IEM, [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/) and the [ROB Virtual Observatory Data Center](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Keep all [conditions and credits](SOURCES.md).
