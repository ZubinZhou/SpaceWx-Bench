# Which warnings can disappear together?

[Public Kp and D5 comparison](../fair/README.md) keeps the same outages for every entry. Conditional Kp audits can change the eligible set when the protected roster changes.

Linear was chosen on the intact 2024 validation period. Across each test period, an interruption removes a file from **every use**, including every backup chain. This check keeps the full order of five model rosters and studies Linear's timely detections and false alerts. All settings use the same two historical test panels. These are post hoc tests of archived forecasts.

## Read a joint report

Use the [same entrant command](../choice/README.md#add-one-service-with-a-csv) for built-in services, a demo or a local CSV. From the extracted root with Python 3.11, NumPy 2.2.6 and C++17, try

~~~sh
python experiments/choice/entrant.py joint --demo --compare linear --out audit
~~~

Open **audit/index.html**. No server or network is needed. The summary CSV contains absolute and remaining counts as well as losses. In each panel:

| File | Contents |
|---|---|
| cases.csv | Each witness, Brier score, intact and remaining detections, merged and lead-specific burden totals |
| events.csv | Lost and newly detected UTC event IDs for each case and all 24 settings. Empty columns mean no such event. |
| fallback.csv | Each displaced decision, probability before and after, threshold and first surviving slot. A backup ID of −1 denotes Base. |
| false.csv | Changed negative targets by lead, under the original thresholds |
| by_size.csv | Feasible lengths, maximum primary loss and full range of losses at tied score maxima |
| report.json | All bounds, exact counts, examples, rule order and eligible group identities. Indices under group_masks refer to eligible, least significant bit first. |
| comparison.json | Optional two-service check on identical missing lists. first_minus_last bounds the remaining count of the first service minus that of the second. |

Read **intact** before comparing minima. Fewer opportunities to lose warnings may reflect fewer original detections. Fixed false positions preserve the alert at every negative bin at each lead. No additions allows removals. These two optima can use different lists. A missing shortest case or a null minimum means the target is unattainable under the stated conditions. A feasible zero is a computed bound.

For each suffix 0–5 the cases fixed, no_new and min_change refer to continuous-any, continuous-first, quiet-day-any, quiet-day-first, the minimum over all four and the minimum over 24 settings. The last uses the maximum changed count across the three threshold multipliers. Cases named shared additionally require two lost group IDs in common. The by-size score control uses exact lengths. Each example has been separately replayed from forecast choices.

## Rebuild the cross-model and update study

~~~sh
python experiments/boundary/study.py --out study
python experiments/boundary/test_joint.py
~~~

The first command checks the following tables against frozen references, except for timings. The second round-trips Linear and MLP through CSV, checks a constant submission against direct singletons and checks rolling validation. This is a local test. Baseline forecasts were not refit.

| Evidence | Question |
|---|---|
| [Service, archive and policy bounds](tables/comparison.csv) · [witness lists](tables/examples.json) | How many detections remain for one service when its false alerts are fixed or can only disappear? |
| [Same-list results](tables/paired.json) | What can happen together to all five bulletin users, both endpoint policies, or all four policies? |
| [Local constraints](tables/local.json) | For each updated intact hit, does any assignment remove it without changing even the neighboring negative decisions? |
| [Fixed-length screening](tables/screen.csv) · [time in microseconds](tables/timing.csv) | What does a finite Brier shortlist recover compared with direct maximization? |

In paired.json, **ranks** protects all relevant rankings, **fixed** also fixes every compared service's negative alerts, and **no_new** permits removals for all. **max_common** is the largest minimum net loss under one list. **shared_two** counts lists with at least two net losses per service and at least two lost event IDs in common. These are continuous events and nominal cutoffs. The four policies use a common calendar and keep each fitted map's own six-service order. File IDs are panel-specific.

For each service, screening uses exactly two files in 2025 and four in 2026. Both algorithms check the same rank and false-position constraints. Screening retains score keys and uses a partial selection with ties broken by run endpoints. It then evaluates net losses only in that prefix. Direct search reads the cached event deltas on all feasible lists. Times are medians of seven passes on one Windows CPU worker, excluding compilation, table construction and the separate complete diagnostic sort. They describe this implementation. Repetitions and small clock variations do not affect the scientific tables.

These checks use the same previously inspected archives. Five models share inputs and most events. Many feasible lists may affect very few distinct episodes. Counts give no interruption probabilities.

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

Indices are zero-based in the eligible calendar. The full budgets are 33 and 27 files in at most two runs, with consecutive slots exactly 12 hours apart. The empty list is allowed. A gap between adjacent IDs starts a new run. This reference command fixes the released rosters. Use the separate [entrant workflow](../choice/README.md#add-one-service-with-a-csv) for a new probability file.

## Read the results

- Panel keys are 25 and 26. The four rules in order are continuous events with any qualifying target, continuous events with first target only, then the same two rules after requiring 24 consecutive quiet hours to separate groups. Quiet bins remain negative. F counts changed false alerts on (lead, negative target) pairs.
- For each case, net, lost and gained use the four rules above, nested within minimum notice of 12 then 24 hours, nested within cutoff multipliers 1, 0.95, 1.05. Positive net means fewer timely detections. Each of the 24 settings has its own intact hits. First-bin outcomes coincide at both notice thresholds. Times are UTC. Each change in changed or added uses one multiplier. false_hours merges leads at the original cutoffs. delta_brier_x1000 uses the intact score as reference.
- In fallback, affected counts first choices displaced at 24 and 48 hours. chain takes the first survivor. one_step takes the very next option even when missing. reused counts such impossible calls. direct_base bypasses all backups. The affected rows, cutoffs and original lost IDs are fixed. These two controls are diagnostics, outside the optimization.
- counts gives all lists, all orders unchanged, also F zero, all orders unchanged with at least two net losses in every setting (any F), and the number of maximizers in score. max_zero and min_change give the largest net loss with F zero and the smallest F for a loss of at least two under each rule and then all four together. curve gives the joint maximum at F caps 0 through 8 and unrestricted. zero_lists counts qualifying lists at F zero under the primary rule, 0.95, 1.05, quiet-day grouping and 24-hour notice separately.
- joint24 filters to all orders preserved and at least two net losses in each setting. no_add counts those introducing no false alerts at any multiplier. Of those, two_shared also requires at least two common lost group IDs. pairs and distinct count unique pairs and groups, not independent storms. The groups map uses decimal bit masks indexing eligible from the least significant bit. A group qualifies for this intersection if the intact service hits its first bin even at the highest cutoff and the interrupted service lacks any timely hit at the lowest cutoff and shortest notice. The first condition implies an original hit for its first continuous event in every setting. The second rules out that hit under all settings. Both conditions are necessary because those extreme rules are included. Direct replays intersect actual IDs for one representative per observed mask.
- paired counts intact hits in February–September 2026, with fixed and updated policy indicators in that order. Missing combinations have zero count.

The [table builder](build.py) checks the five-index window for each local term. The [scan](scan.cpp) adds run impacts and corrects shared windows using their joint deletion mask. This bound applies only to these inputs and rules. Retraining, stateful forecasts or longer chains may require a different algorithm. Counts are historical possibilities. No sampling distribution over interruptions is assumed.
