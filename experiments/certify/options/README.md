# Can intact forecasts identify an outage ranking?

Two services issue identical probabilities and alerts with all available files. Only their backup treatment differs. Under admissible shared outages, **either service can win on utility**. The scheduled forecasts, targets and thresholds are held fixed.

| Window | A minus B, timely hits | A minus B, 48H − F | Files at minimum utility gap, zero-based |
|---|---:|---:|---|
| 2025 | 0 to 1 | −24 to +48 | 509–511, 594–596 |
| 2026 | 0 to 2 | −18 to +93 | 355–356, 399–401 |

H counts episodes detected at least 12 hours before onset. F counts hours covered by false alerts, deduplicated across leads. The signs reverse on the assumed utility, not on hits. [Paired endpoints](tables/kp/backup_pairs.csv) · [Changed alerts](tables/kp/changed_alerts.csv) · [File index](../shared/calendar.csv)

## Run offline

From the checkout or extracted comparison kit, use Python 3.11 and NumPy 2.2.6. Choose fresh output directories. Results are checked against the 15 reference tables. The commands require no private files.

~~~sh
python experiments/certify/options/reproduce.py backup trial-backup
python experiments/certify/options/reproduce.py radio trial-radio
python experiments/certify/options/reproduce.py grid trial-grid
~~~

Or run `python experiments/certify/options/reproduce.py all trial-all`. The scripts preserve assertions, compare integer endpoints and replay realizing lists. Validation MAE is checked to 1e-7. Different math libraries can change nearly tied fits or witnesses.

## Use the version export with your own model

~~~sh
python experiments/certify/options/export.py version-data
python experiments/certify/options/fit_csv.py version-data my-models
python experiments/certify/run.py prepare KP --out original
python experiments/certify/run.py compare KP --data original --predictions my-models/age.csv --against my-models/base.csv --out my-report
~~~

See the [model contract](../README.md#bring-a-model). Results of this command compare two ordinary models. Only the backup audit constructs the intervention in the table.

- **train_options.csv** has 7,852 rows from 3,288 covered training issue/lead groups. The weights in each group sum to one. Use them for fitting. The original primary-only export is unchanged.
- **query_options.csv** preserves all 29,868 validation and test IDs. Supply id,p for every option. Fields include issue and target UTC, lead, native probability, bulletin Kp, file ID, scheduled and printed UTC, and age_h measured from the later of those two times. The archive clock is a proxy for availability. Use only the visible option for prediction.
- **audit_rank.csv** is for the evaluator only. Rank 0 denotes the historical primary. An operator cannot necessarily observe this rank during an outage. The isolated example uses only the two feature CSVs. It is an internal interface check.
- A uses a separate logistic fit per lead on native log odds and Kp. B keeps A on primary and terminal paths, replacing only backup predictions with a fit adding age and its interaction with Kp. The two ordinary models always apply their own fit. In the [eight-service roster](tables/kp/ordinary_summary.csv) entry is A, other is the ordinary age model and fallback is Base. Age is not guaranteed to improve prediction.

## A second loss and a sensitivity check

[D6 results](tables/d6/summary.csv) include the four reference rules, two ridge fits and a shallow boosted tree ensemble. The two ridge fits use current flux and forecast change, with the third feature adding the observed change from the prior report. All learners fit observed minus current flux. The tree uses all three features. Missing prior means zero change. [Model selection](tables/d6/validation.csv) · [Signed differences](tables/d6/pairs.csv) · [Calendars](tables/d6/calendar.csv)

Divide raw D6 ticks by den to obtain sfu. Centered sets the score of both services to zero on current-file loss before computing separate extrema. It removes the list-dependent common terminal loss and preserves every same-list gap. The opening issue of 31 December 2023 at 23 UTC belongs to the 2024 panel. Cross-panel priors remain available. Annual windows reuse pooled data. The shared shortlist differs from separate extrema in every window, and agrees with the lead bound in each. The pooled Trend margin over Ridge-3 spans −0.132 to +0.195 sfu.

[24 settings](tables/grid/gates.csv) · [All 720 pairs](tables/grid/grid.csv) · [Roster identities](tables/grid/summary.csv) · [Seven costs](tables/grid/cost_grid.csv). Validation negative caps vary independently of the fixed 5% outage cap. Uplus doubles credit for episodes reaching Kp 7. Ten settings shorten both shortlists, three also meet the repeated-pair condition. All 720 utility minima match the segment bound. The settings share observations and include the original default results.

For the default unweighted episodes, replace 48 by c > 0. [Roster intervals](tables/grid/rosters.csv) use open intervals for distinct endpoints and a singleton for equal endpoints. Both independent and shared lists in both windows keep their c=48 membership for 42 < c < 54. [Pair regions](tables/grid/regions.csv) are open, with blank endpoints for no strict region. To reproduce them, map c to x=c/(1+c). Every feasible pair of lists requires x ΔH − (1−x) ΔF > 0. Minimize at the current two endpoints, cut at the exact rational zero of any violated line, and repeat. Once both endpoints are nonnegative, positivity at the midpoint rules out an identically zero line. Replay each active list. [Constraints and witnesses](tables/grid/constraints.csv)

The [plan](PLAN.md) and [time and checksum](FREEZE.txt) distinguish previously inspected reviewer pilots from the extensions. All data are historical. No new blind test or estimate of operational cost is implied.