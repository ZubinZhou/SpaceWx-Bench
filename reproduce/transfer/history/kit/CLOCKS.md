# Reading a reported time

Exploratory documentation check after completing the historical transfer tests, using their immutable inputs and dates. The prior pilot had already observed differences at the minute labelled 12:30 UTC. Do not produce predictions, revise clocks, estimate delivery times or recompute loss.

For each Belgian period count every bulletin record by intake status. Restrict the two-clock comparison to dates that have both a usable text record and the identical dated three-number vector with one common issue time in the archived first ROB table. Record exclusions and the number of records per date. Compare the end of the later printed minute against the exact table timestamp for each of the three archived deadlines (12:30, 13:00 and 14:00 UTC) and the end of the minute labelled 12:30. Count all four eligibility cells. Also check what happens if the table time is rounded up to the last second of its own minute. Keep the forecast date fixed. For each clock count a date once if any comparable record meets that deadline on that date. Report raw calendar dates and the interior date windows that permit a full three-day comparison. The analysis concerns fingerprints of archived metadata, not choices made by a consumer.

The [forecast table](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core) documents a possible default of 750 minutes after the start of the forecast date. Count exact matches to this time. An individual match cannot establish whether the time was imputed. The second export is reserved for the earlier provenance audit. No other products or new data enter.

SpaceWx-Bench. Scientific use of data from [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/) and the ROB Virtual Observatory Data Center. Retain [provider notices](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/SOURCES.md).

## What changes at 13 UTC?

Both screens require a usable text and the same dated forecast in the table, with one unambiguous table time. The text screen uses the later minute of two printed headers, at second 59. For multiple matching texts count the first time any qualifies. The table screen uses the reported time to the nearest second. Each row counts dates, including the last two days of each period. Neither a matching vector nor a qualifying clock proves receipt.

| Forecast dates | Comparable | Both | Printed only | Table only | Neither |
|---|---:|---:|---:|---:|---:|
| June 2001–2012 | 4,022 | 3,358 | 0 | 664 | 0 |
| 2013–September 2026 | 4,926 | 4,563 | 10 | 37 | 316 |

In the early period, all 4,022 values equal 12:30 UTC. Only 566 have the same issue minute as the text. No field tells us how many were imputed. In the later period, 113 of the 4,926 values equal 12:30 UTC. Using the end of every table minute reduces 37 to 36. Right at 12:30 the choice of seconds especially matters. At 12:30:00 the early table admits every comparable date if taken literally and none under the end-of-minute rule.

The daily denominator is distinct from Table 4. The early period has 4,232 scheduled dates. On 45 there is no text and on 165 the text does not pass intake. The later period has 5,021 dates. Two lack text, 89 have no usable text and four usable dates fail the joint match. `coverage.json` includes counts by exclusion and multiplicity. `clocks.csv` also reports the interior window excluding the final two dates, so both 13 UTC tests recover the 3,356 and 4,561 jointly eligible complete reports in Appendix B. The main score uses only the bulletin clock.

## Reproduce

From the extracted **complete** package, run the following instead of the entire audit for just this calculation, using the input file inside the extracted standalone study.

```sh
python -IBS -m zipfile -e SpaceWx-Bench-Transfer.zip local
python -IBS clock.py local/transfer/inputs.zip timing
```

The full audit calls the same program with `out/clocks` as its destination. The independent check is optional. After [raw source recovery](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/README.md), point `raw` to the source directory containing `sidc/` and `pre/`. This second parser reads 9,212 original bulletins and the first, hash-matched table directly. It checks 128 cells by an independent SQL aggregation. It explicitly rejects an internal time written as `12UT` on 29 December 2002. Reading it as 01:02 would silently admit a malformed record.

```sh
python -IBS check_clock.py raw timing
```
