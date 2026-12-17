# Which warnings can disappear together?

Linear was chosen on the intact 2024 validation period. Across each test period, an interruption removes a file from **every use**, including every backup chain. This check keeps the full order of five model rosters and studies Linear's timely detections and false alerts. All settings use the same two historical test panels. These are post hoc tests of archived forecasts.

## Replay or prove a bound

From the checkout or extracted Choice kit root, use Python 3.11 and NumPy 2.2.6. The first command uses only the published forecasts. The second also compiles a C++17 program in a temporary directory and enumerates the entire budget. On Windows use a Visual Studio developer shell. On Linux use a compiler named c++. Keep assertions enabled. The optional output path must be new.

~~~sh
python experiments/boundary/check.py --out events.json
python experiments/boundary/check.py --full --out scan.json
~~~

Both commands check the [input digests](inputs.json). Preserve original file bytes, including line endings. The [reference output](results.json) contains the summary and direct replays. The calculations use [the offline replay data](../../paper/Choice.html) for integer losses and the original Linear probabilities in the [forecast bank](../choice/bank/) for exact threshold decisions. In the kit the bank is included locally. See [source credits](../choice/CREDIT.md).

| Example in cases | 2025 file IDs | 2026 file IDs | What is fixed |
|---|---|---|---|
| original | 175, 535 | 100, 101, 264, 265 | All ranks and every false target by lead. Shortest loss of two timely detections under the primary rule. |
| matched | 121, 143 | 37, 208–210 | Same counts and constraints. Maximize Linear's Brier loss. No timely events change. |
| joint | 153, 154, 500–503 | 38, 39, 210, 211 | All ranks, at least two net misses under all four rules. Minimize changed false positions then file count. Both examples only remove false alerts. |
| score | See JSON, including score_2 | See JSON | Maximize Brier loss at the full budget under the original rank and false-alert constraints. All maximizers are retained. |

Indices are zero-based in the eligible calendar. The full budgets are 33 and 27 files in at most two runs, with consecutive slots exactly 12 hours apart. The empty list is allowed. A gap between adjacent IDs starts a new run. The search fixes the released rosters. Use the separate [entrant workflow](../choice/README.md#add-one-service-with-a-csv) for a new probability file.

## Read the results

- Panel keys are 25 and 26. The four rules in order are continuous events with any qualifying target, continuous events with first target only, then the same two rules after requiring 24 consecutive quiet hours to separate groups. Quiet bins remain negative. F counts changed false alerts on (lead, negative target) pairs.
- For each case, net, lost and gained use the four rules above, nested within minimum notice of 12 then 24 hours, nested within cutoff multipliers 1, 0.95, 1.05. Positive net means fewer timely detections. Each of the 24 settings has its own intact hits. First-bin outcomes coincide at both notice thresholds. Times are UTC. Each change in changed or added uses one multiplier. false_hours merges leads at the original cutoffs. delta_brier_x1000 uses the intact score as reference.
- In fallback, affected counts first choices displaced at 24 and 48 hours. chain takes the first survivor. one_step takes the very next option even when missing. reused counts such impossible calls. direct_base bypasses all backups. The affected rows, cutoffs and original lost IDs are fixed. These two controls are diagnostics, outside the optimization.
- counts gives all lists, all orders unchanged, also F zero, all orders unchanged with at least two net losses in every setting (any F), and the number of maximizers in score. max_zero and min_change give the largest net loss with F zero and the smallest F for a loss of at least two under each rule and then all four together. curve gives the joint maximum at F caps 0 through 8 and unrestricted. zero_lists counts qualifying lists at F zero under the primary rule, 0.95, 1.05, quiet-day grouping and 24-hour notice separately.
- joint24 filters to all orders preserved and at least two net losses in each setting. no_add counts those introducing no false alerts at any multiplier. Of those, two_shared also requires at least two common lost group IDs. pairs and distinct count unique pairs and groups, not independent storms. The groups map uses decimal bit masks indexing eligible from the least significant bit. A group qualifies for this intersection if the intact service hits its first bin even at the highest cutoff and the interrupted service lacks any timely hit at the lowest cutoff and shortest notice. The first condition implies an original hit for its first continuous event in every setting. The second rules out that hit under all settings. Both conditions are necessary because those extreme rules are included. Direct replays intersect actual IDs for one representative per observed mask.
- paired counts intact hits in February–September 2026, with fixed and updated policy indicators in that order. Missing combinations have zero count.

The [table builder](build.py) checks the five-index window for each local term. The [scan](scan.cpp) adds run impacts and corrects shared windows using their joint deletion mask. This bound applies only to these inputs and rules. Retraining, stateful forecasts or longer chains may require a different algorithm. Counts are historical possibilities. No sampling distribution over interruptions is assumed.
