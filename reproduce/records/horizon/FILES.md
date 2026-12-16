# Reproduction and field guide

[Start](README.md) · [Clocks and exposure](METHODS.md) · [Source versions and reuse](RIGHTS.md)

Use `python -IBS check.py --extract tables` for the following files. The 28 members are pinned in `expected.json`. `summary.json` gives derived counts, missing-peak bounds and the exact US tie. `audit.json` gives independent check counts, the synthetic pair and the small test results. `SHA256SUMS` covers the distributed study files except itself.

| Path under the extracted folder | Interpretation |
|---|---|
| `plans/validation.csv` | Earlier validation scores for every candidate. The signed ordinary, pooled and lead totals are in the units of the corresponding test table. `feedback` hashes the sorted unique earlier label dates, values and release clocks used by this fold. |
| `plans/picks.csv`, `plans/plans.json` | Choices, menu-order ties, exact rational objective in integer units per use, cutoffs and SHA-256 receipts. `portfolio` has no common scalar objective. |
| `solar/`, `fitted/`, `demand/` | Five fixed D6 panels, US ridge forecasts, and GB history. Each contains `crossings.csv`, `grid.csv`, `witnesses.csv` and `mechanism.csv`. |
| `solar/allocation.csv` | Count decomposition for comparisons starting strictly positive at all leads. Contributions are signed from short to long. |
| `demand/peaks.csv` | Each unverified use and maximum absolute change in its signed gain, in half MW. No filled labels. |
| `chronology/` | D6 decision-year tests. As above with `crossings.csv`, `grid.csv` and `witnesses.csv`, plus `years.csv` for the ordering, `bands.csv` for nominal paired perturbations and `use.csv` for the two post-analysis ratios. |
| `US/`, `GB/` | Each contains `test.csv` for later path totals and `leads.csv` for later individual outcomes. |
| `guide/regions.json` | Offline map certificates, one entry per D6 panel, roster and contract. `dates` is the ordered ID list. `lost` uses zero-based indices. `totals` are signed half-sfu vectors. `polygon` gives integer rays. Divide by the coordinate sum to get weights. Each retained dot product must be strictly positive. |

## Read a comparison

Rows are long by domain, panel, scope, rule, reference, recovery contract and budget. Percent values are 0, 1, 5, 10, 25 and 100. Each maximum is floored to an integer. `reports` counts exposed releases, `uses` counts verified forecasts including common fallbacks. Slash-separated vectors have the order given in `leads`, ascending in hours for D6 and days for demand. Divide an integer total by `scale` and the corresponding count to get a mean in sfu or MW. Default scales are two per sfu or MW for fixed rules and demand, and 10¹⁰ per sfu for issued US regressions and later US choices. Event times use UTC. Empty entries indicate unavailable or inapplicable quantities. They are distinct from zero.

* `crossings` contains initial signed totals, first nonpositive count, values on either side and the equalized damage threshold. A blank crossing is unreachable. The digest covers the entire sequence of integer minima for every count from zero to the number of reports, serialized by `protocol.dump`.
* `grid` retains pooled and separately minimized totals, M (`pooled`), A (`separate`), U (`least`) and the two differences. `mixed` means positive M and nonpositive U. `fails` means M is already nonpositive, which alone makes no claim about arbitrary weights. `all` means U is positive. `floor` and `bound` give the exact and decimal conservative fraction. `exact` and `fraction` give the sharp fraction. `critical` lists all minimizing leads.
* `witnesses` includes every adverse lead when the pooled score passes. `final_exact` and `final_weight` are the resulting share of the stated lead. `calls` counts weighted optimization steps after finding that lead's own minimum. `dates` lists the lost release dates, separated by vertical bars. `witness_total` and `witness_leads` refer to the same dates.
* `mechanism` contrasts the shortest lead with **every** other lead. `initial_gap` and `damage_gap` are short minus longer means. Damage can use different minimizing sets for the two leads. `common` is the absolute allowance per use. For controls with any initial failure, the ordering diagnostic is marked `not_positive`.
* In `years` and the related tables `full` describes the decision year in question. `annual_triples` counts that year's retained triples. `only` uses them and `omit` removes them. Other earlier inputs remain protected. `effective` in the bands is the reciprocal of the sum of squared block shares. It is a concentration diagnostic.
* In `test` the reference cost is a total in integer units. All `delta` columns are signed improvements relative to the pooled selector. A policy's own minimizing set and weakest lead can change. `same_low` and `same_high` bound the paired total contrast over a common mask. `path` separates periods with vertical bars and leads with slashes, ordered by year or quarter. The `stated` flag in `leads` identifies the lead a focused selector optimized. Calendar subperiods overlap.
* `US` uses the full sequence, the sequence without initialization, and each target year. `GB` uses the full sequence, each decision quarter and leave-one-test-year-out aggregates. The latter omit evaluation quarters, retaining actual earlier feedback available for later choices.

## Code map

`protocol.py` and `restore_us.py` pin the inputs. `issued.py` and `radio.py` build the ledgers. `select_rules.py` chooses before `sealed.py` admits scoring. `optimize.py` implements exact oracles, `margins.py` handles thresholds and decompositions. `experiments.py`, `seasons.py` and `application.py` create the tables. `regions.py` and `viewer.py` make the decision aid. `weights.py` accepts external data. `alternate.py` and the three `audit_*.py` files implement the second calculation. `selftest.py` checks tiny cases, altered inputs, the adapter and release cutoffs. `readout.py` produces the digestible results. `check.py` is the entry point. Files tagged as original rights or source records retain their original wording and refer to their upstream kits.
