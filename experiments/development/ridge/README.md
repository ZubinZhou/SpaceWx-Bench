# Does the result depend on which models enter?

This post hoc study adds a development baseline to the [fixed Kp experiment](../../choice/README.md). See [what was decided before the ridge entries](PLAN.md). The ranking and warning analysis below was added after observing those entries. It uses the same forecasts and controls the exact order of every service.

## Replay two sets of missing files

Use 64-bit Python 3.11 with NumPy 2.2.6 in this folder. The scripts read the parent study in the full repository or the Choice kit. Use new output paths. The first command checks all five rosters without fitting or compilation.

~~~sh
python witness.py
python case.py --panel fixed-year25 --roster both --lost 175 535 --out example25
python case.py --panel fixed-year26 --roster both --lost 100 101 264 265 --out example26
python case.py --panel fixed-year25 --roster logit --lost 563
~~~

Printed columns are state, model, Brier × 1,000, timely detections, merged false episodes and merged false hours. A negative event advance means the first matching alert was after onset. An empty advance means that no matching alert was issued. With the two example lists every rank stays in place, Linear loses two timely alerts in each period, and each negative target's alarm status at each lead is unchanged. These are retrospective witnesses.

| Value of --roster | Starting from the six matched services |
|---|---|
| six | No additions |
| frequency | Add the frequency estimate from the original example |
| ridge | Add ridge using the native probability |
| logit | Add ridge using the log odds of the native probability |
| both | Add the frequency and log-odds ridge entries together |

All rows retain the same original six forecasts, common Base action on uncovered rows, earlier validation cutoffs, fixed target bins and two-run clock. Each addition receives its own per-lead validation cutoffs. Linear wins validation Brier and minimizes validation regret across the five rosters. The direct numerical bulletin comparison has its own thresholds and is outside this exercise.

## Reproduce and extend

~~~sh
python verify.py --fit-only --out refit
python verify.py --jobs 3 --out entries
python order.py --jobs 3 --out ranks
python short.py --out shortest
~~~

Allow several minutes on a CPU. The second and third commands require a C++17 compiler on a little-endian system. Use --cxx with a compiler path if needed. Verify.py fits both models to 3,288 latest-covered training calls. Its outputs for the 29,868 query rows must agree with the fixed [pointwise submissions](inputs) within 10⁻¹¹. Enumeration starts from those submissions. The last step searches just the minimum lengths established in the previous step, using NumPy. The scripts compare regenerated tables to the published files.

To submit the same fits yourself, first run the [entrant preparation](../../choice/README.md#add-one-service-with-a-csv). Run **python submit.py data_for_model submissions** here, then score either CSV with the parent entrant program. The development-to-study [crosswalk](../crosswalk.csv) and [fixed-date ridge control](../matched.csv) use a different training and serving contract. A model trained on all rows and both leads, with its own missing-data response, cannot enter unchanged.

## What the tables mean

- [Selection](results/selection.csv), [summary](results/summary.csv) and [front](results/front.csv) describe the three additional rosters. The corresponding six-service and frequency results are in the parent experiment. [Replay](results/replay.csv) and [warning counts](results/warnings.csv) give concrete cases. The same adjacent pair does not preserve all ranks for every enlarged roster.
- [Order](results/order.csv) counts only lists preserving every pairwise Brier sign. The **burden** rows also require both merged false starts and false hours for this service to be at least their intact values. **first_one** and **first_two** are the least losses needed to reduce its timely count by at least one or two. A value of −1 means impossible. **worst_ids** gives an example maximizing that reduction, breaking ties by fewer losses. Each row has its own optimizing list.
- [Large margins](results/large.csv) compares the new strict winner with the original leader on the same list. Require its margin over every other service to exceed delta. Positive differences mean more misses, false starts or negative bins, the last in three-hour units. Minima and maxima can occur on different lists. Four-integer IDs encode start, length, second start, second length. No counts are probabilities.
- [Short lengths](results/short.csv), [qualifying lists](results/short_lists.csv) and [direct checks](results/witness.csv) use the validation choice, Linear. At the minimum lengths we first require two fewer timely events, the same complete ordering within each of the five rosters, and unchanged false counts and duration. We then compare false-target identity after merging leads, and finally at each lead. Exactly one list per period passes the last test. The relaxed upper bound of two and its minimum file count also apply under these stricter requirements because the witnesses attain both. The two examples do not lose any detections when scoring only groups reaching Kp seven. The high-activity result from the main study comes from a separate search.

All model searches here are secondary analyses of a known historical archive. Source and reuse conditions are in [CREDIT.md](../../choice/CREDIT.md). Keep those terms with the submissions.
