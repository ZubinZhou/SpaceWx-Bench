# Reading the paper against the checks

## Why retain the file identity?

Two files contribute differences (−3, +1) and (+1, −3) for two leads. An absent file contributes (0, 0). Both totals start at −2. Remove either file and one total remains negative. Remove both and both tie. Now pair the same numbers as (−3, −3) and (+1, +1). Losing the first file reverses both. Every separate distribution, starting margin and minimum individual count is unchanged. The different answer is caused entirely by the links. This synthetic calculation needs no space physics and generalizes to any shared report.

A fully observed, paired accuracy comparison can use ordinary scores. A claim about a forecast *update* also requires the alternative at that deadline. A claim about simultaneous reliability across leads or targets requires the file-to-decision mapping and the fallback under each missed issue. A claim over uncertain labels requires the target-to-outcome mapping. Existing verification and optimization techniques can be used with these inputs. SpaceWx-Bench supplies explicit calendars, linked alternatives, examples where the distinctions matter and controls where they do not.

## From the synthetic case to a historical one

The radio study uses the original 1,004 targets per lead at 21, 45 and 69 hours. The 1,006 decision dates are the union, including three days in December 2023. A decision uses an observation and forecast from the same report. Without a usable pair both regression arms take the same backup. Annual fits remain fixed. All ten comparisons favor adding the forecast to that model, although the augmented H model at 21 hours still trails observation persistence on the sample. A prediction subject to different feedback needs its own sequential replay.

With at most 3,542 extra seconds, 985 reports can miss. Only nine can miss at 3,541 seconds because a printed 22 UTC issue minute ends at 22:00:59. The one-second jump reflects a time convention. It estimates no delivery probability.

| Question for ten gains | Answer on these dates | Where after `check.py out` |
| --- | --- | --- |
| Does one common extra delay change every sign? | No. The maximum delay gives ties. | `out/timing/matched/uniform.csv` |
| Can one continuous full-cap interruption reverse them? | No among 506,521 intervals. | `out/timing/matched/comparison.csv` |
| How many reports must be late? | Hardest separate minimum 209, shared minimum 230. | `out/timing/matched/columns.csv` |
| Are losses large in an optimal file list? | Two optimal lists give smallest opposite gaps of 0.00043 and 0.00177 sfu. To exceed 0.10 sfu everywhere takes 263 files. | Compare `out/legacy/earlier/core/study/margins.csv` to `out/timing/matched/columns.csv` and see `Calendar and effect size` in `out/legacy/earlier/evidence.json`. |
| Can each gain become a loss greater than half its size? | Separately yes, with the hardest needing 490 reports. Together impossible even with unlimited files. | `out/timing/why.json` and `out/timing/size/limits.csv` |
| How large can all opposite gaps become? | A common history can achieve at least 43.126% per column. Every history has at least one column at or below 43.134%. In absolute units the corresponding bounds are 0.487140 and 0.487411 sfu. | `out/timing/size/limits.csv` |

The file lists minimize a count. Distinct lists at the optimum can have different gaps. In the relative calculation each column uses its own original magnitude. In the absolute calculation all columns use sfu. Both size bounds are discrete optimization results on fixed records. A wider statistical band can still include zero.

### The five-file argument

For the three history regressions, compute the difference in absolute error with the field minus without for each lead. Group by decision date. At this cap retaining the file preserves all three entries. Missing it zeroes all three. Keep a date only if its **sum** is positive. After dividing by 1,004 the largest possible sum of reverse gaps is 2.0189406 sfu. Half the sum of the three original gains is 2.2254518. This already rules out half-size reversals for all ten. The sum of three separately optimized gaps is 2.7581909. Signs differ on 404 decisions. Both `quick.py` and `out/study/audit/why.py` reconstruct this calculation from the five original numerical CSVs with independent code.

### Where the conclusion weakens

1. Overlapping study settings reuse records. In 31 of 75 settings at least one comparison cannot cross the requested threshold. Eight are possible only separately. All 36 shared reversals require more files than the hardest separate minimum. Seventeen admit a single interruption. None admit a common delay. Restricting misses to current reports or zeroing affected dates reproduces the joint minima in all 75. On one previously tied NCEI date the full mechanism changes both losses. Local realism need not change the overall answer.
2. For the four bulletin panels, imposing a shared history increases the minimum count but leaves the largest relative fraction unchanged. In 2023–25 both archives have individual maxima of three files for the hardest sign change, yet need four or six jointly. IEM and NCEI are related archives. Their agreement is not independent evidence of performance.
3. All 8,192 assignments of the recorded verification menu preserve the ten individual half-gap results and the three-lead obstruction. They do not test unrecorded versions. Among block omissions, the conflict persists in 38/39 at 28 days and 17/20 at 56 days. The older December convention gives 39/40. For cases where the simple proof fails, separate integer checks settle feasibility. The joint 95% sampling bands for the 0.207 sfu shortfall span zero, as do the bands for five of the ten separate half-gap margins.
4. These are post-hoc questions on examined periods. Annual forecasts, thresholds and results from earlier studies were available. No claim of prospective validation, operational superiority, causal effect or optimal withholding policy follows.

Use numerical mode to obtain `rerun/timing/stability/` and `rerun/timing/sensitivity/`. The documented [design sequence](https://github.com/ZubinZhou/SpaceWx-Bench/blob/60614884e08838d7b5464dcede03fc1e8ec22a2f/experiments/audit/EVIDENCE.md) records which questions followed earlier results.

## Six distinct ways to use the benchmark

| Task | Contrast or failure that a single aggregate would hide | Starting point |
| --- | --- | --- |
| D1 | Changing only the backup shrinks the contribution of the same 42 first-coverage cases from 0.592 to 0.062 nT². | Section 4 and `D1_gain_nT2` in the reader |
| D2 | Early years contribute 96.7% of the net Dst advantage for tree occupancy. On complete histories the streams nearly tie and both help conditionally. | Section 4 and the original [model entry](https://github.com/ZubinZhou/SpaceWx-Bench/blob/60614884e08838d7b5464dcede03fc1e8ec22a2f/experiments/refresh/entry.md) |
| D3 | The Orbiter half update is safe over the stated range of missing speeds. A wider range or another spacecraft removes that guarantee. | Section 5 and `D3_gain_km2_per_s2` |
| D4 | A three-hour profile can raise error and detect more storms by warning more often. Timing comparisons retain warning count. | Section 6 and `D4_profile_vs_mean` |
| D5 | Two services admit a common partial revision for one of four periods. The minimum Brier gain can be tiny. Warning costs may disagree. | Section 5 and `D5_share_beating_both` |
| D6 | At 45 hours a fixed sign rule improves over one global weight. Differences from a continued split fit remain uncertain. | Section 6 and `D6_Global_minus_Fixed_MAE_sfu` |

### What replay actually checks

The numerical path recreates 104, 150 and 174 nested positions at each of two block widths. These are reused columns. In the final family 154 positions support simultaneous bands and 20 do not. The new physical replay starts at block and orbit sums and counts. A second implementation checks all 60,000 stored physical maxima, the supported columns and released endpoints. Optional single-day deletion extrema from an earlier study are outside this summary. Training models, regenerating raw predictions or changing the physical block definitions requires the original observation editions. Exact data terms and credits are in [SOURCES.md](SOURCES.md).

The checks bind old exhibits to the current source, validate selected numerical statements against the results, recompute two new displays and reject deliberately broken inputs. They cannot certify every line of prose, eliminate choices made after inspection, enforce disclosure by participants, or verify user receipt times.
