# Record and result dictionary

All CSVs use UTF-8, comma separators and a header. A blank first-erasure entry means the strict improvement survived all tested budgets. Zero means it was already absent. The rate grid is 0, 1, 5, 10, 25 and 100 percent, always rounded down to a count for worst cases. Use exact integer totals for comparisons. A suffix `2` denotes twice the physical total in MW or solar flux units (sfu). Divide such loss differences by twice the appropriate use count to obtain a mean. The grid and mean columns with fixed decimals are already in physical units. Never compare magnitudes between the two domains.

## Input archive

* `NDFD.csv` uses `publishTime` as the publication proxy, `forecastDate` as the target settlement day and `demand` as peak MW. One batch is a single timestamp. `INDO.csv` identifies a half-hour by `settlementDate,settlementPeriod` with UTC `startTime` and `publishTime`, and gives the half-hour average in `demand`. Dates are ISO calendar dates and timestamps have a trailing Z. See [source definitions and rights](RIGHTS.md).
* `target.csv` contains the solar verification date, observed flux, source and version. The five `*-base.csv` members are sealed scheduled predictions. N96, N15 and N24 are US reports, B01 and B13 Belgian. A row gives `day,target,step,deadline`, whether the new forecast is `active`, and the observation, forecast and history release identities. `prior` and `backup` use whole sfu. Predictions `x,raw,mid,trend,capped,direction` use **half** sfu. An unavailable current update yields a common backup. History can be absent. Verify the unchanged members against [original input hashes](solar/inputs.json) and [prediction hashes](solar/issued.json).

## Replay stages

The small `tables.zip` contains the following result groups without the large regenerated candidate and adapter files. `expected.json` indexes all 49 output files of the full run. Each stage contains credit information. Retain [CREDIT.txt](CREDIT.txt) when extracting tables.

| Directory | Read first | Interpretation |
|---|---|---|
| `offered` (regenerated) | `batches.csv`, `candidates.csv` | Dated batch and one row per scheduled use. `history` lists newest to oldest as `timestamp=MW` separated by a vertical bar. Reserve source day and guarded availability, alternative reserve and grouping key are separate. No realized loss. |
| `frozen` | `training.csv`, `choices.csv` | All prior objectives as twice total MW error, followed by winning policy IDs for each quarter, budget and selector. |
| `primary` | `comparisons.csv`, `stress.csv`, `grid.csv` | T and P compare against protected lagged forecasts. Under `shared` the lagged comparator loses the same reports, so the stressed difference need not equal the change in replacement error. The displayed prior and new MAEs are nominal. |
| `primary` | `periods.csv`, `calendar.csv`, `missing.csv` | Day-level completeness and publication guard. Schedule, prior availability and repeats by lead and weekend. Missing-peak bounds, including the partial-day lower bound. `errors_*` columns in calendar are sums of whole MW. |
| `primary` | `coefficients.csv`, `curves.csv`, `sets.csv` | Signed damage terms `r1` to `r13` for intervals ending on a batch date, the exact upper damage at every count and a single-run stress. Lists of lost dates use slash separators. |
| `primary` | `fields.csv`, `field_curves.csv`, `field_grid.csv`, `completions.csv` | Loss-summary resolution, remaining gains at each count, coarser decisions and whether a dated archive of latest and earlier pairs identifies replacement values. The `single` column counts singleton bins. |
| `primary` | `quarters.csv`, `selection.csv`, `quarter_sets.csv`, `sensitivity.csv` | All test-quarter costs, pooled mean errors, common-shock extrema and sign sensitivity. `iid_num2/iid_den` gives twice the expected total error. `delta_P` is a cost difference against ordinary selection, not a gain. |
| `mechanisms` | `mechanisms.csv`, `path.csv` | Run caps and guaranteed surviving options. `p5`, for example, is twice the total remaining gain at 5%. `insured_depth` denotes archived coverage from the run cap. `insured` denotes the extra protected backstop. Path counts and damage split by actual fallback use are in whole MW. |
| `mechanisms` | `solar.csv`, `solar_terms.csv`, `solar_curves.csv`, `solar_grid.csv`, `solar_sets.csv` | Permanent solar history suppression. `lag1` through `lag3` are signed pair terms in half-sfu indexed by distance **in exposed IDs** ending at the stated batch. |
| `mechanisms` | `annual.csv`, `annual_choice.csv`, `annual_sets.csv` | January choices held for the complete year. The quarter field identifies when the decision was made. |
| `years` | `partitions.csv`, `same_loss.csv` | All time splits of the run-cap checks and shared masks. `T_low2` is the optimized lower gain. `T_here2` and `P_here2` use exactly the same dates. `exits` counts emergency substitutions among all scheduled uses. |
| `checks` | `audit.json`, `unknown_peaks.csv`, `adapter/result.json` | Independent calculation counts, exact fixed-mask gain ranges for missing peaks and the generic interface demonstration. |

Region labels `GB12` and `GB3` indicate +2 to +13 days and +2, +7, +13. Scope `transition` covers the partial publication record beginning 27 April 2021. No reported NDFD batches were found in the requested earlier years. In `complete` only fully verified release rows enter the sensitivity and omitted batches remain protected. Scopes `older` and `seasonal` are admissible alternative completions of hidden forecast entries, used to check identifiability. They are not replacement data releases.

Selection codes `0, 2, 4, 7, 10, 13, 50` mean protected lagged only, five progressively longer prefixes that adopt the replacement feed through the named lead, and the midpoint of the two feeds at all leads. `ordinary` chooses on no-outage error. `month` chooses on the anonymous T bound. `T` and `P` select on their respective worst costs. `fixed` rows always use the named control. All error comparisons use the same calendar within a panel.

## What the independent checks test

The second implementation reconstructs UTC periods, prior forecasts and reserves in a different order. It computes every UK stress curve by splitting off a final run. Solar bounds use reverse traversal, and the validation check computes costs afresh with guarded earlier facts. Exact small instances include missing IDs, repeated releases, zero weights, signed comparators and interactions. The synthetic tests do not count as forecast data. Code entry points are `check_data.py`, `check_algorithm.py`, `independent.py`, `check_main.py`, `check_choices.py`, `check_solar.py` and `check_explanation.py`. [Model adapter](TOOL.md) · [Methods](METHOD.md).
