# Which comparisons depend on sharing an outage?

A single archived bulletin can serve several forecasts. Start with the [two-run Kp calendars](calendar.csv). A file index denotes the same missing bulletin for every service and lead. All forecasts are still due. An older version can replace a missing primary, followed by a fixed terminal forecast if needed.

## Read one result

In 2025 Residual and Linear detect 29 and 26 episodes with intact input. Remove files 65–68 and 535–549 inclusive. They now detect 24 and 25, with 1,101 and 1,227 false-alert hours. The network loses by one detection but saves 126 hours on that list. Try a different exchange rate before declaring a winner.

| Objective | 2025 retained, separate → shared | 2026 retained, separate → shared |
|---|---:|---:|
| Timely hits H | 4 → 4 | 4 → 2 |
| 48H − F | 3 → 2 | 5 → 2 |
| 48(H + S) − F | 5 → 3 | 5 → 5 |

F counts false target hours once across leads. S counts timely hits with observed peak Kp ≥ 7. The weight is hypothetical. Separate takes the minimum score of A minus the maximum of B, allowing different outages. Shared minimizes the gap on one list. Only a strictly positive minimum rules out B. The 2025 utility shortlist loses MLP by just six equivalent hours. [Model identities](gates.csv) · [Smallest gaps and files](protocols.csv) · [Finite boundaries](endpoints.csv)

## Verify offline

Run from the root of a checkout containing this folder, with Python 3.11 and NumPy 2.2.6. The base comparison kit supplies the underlying evaluator. This folder adds the paper's structured controls.

~~~sh
python experiments/certify/shared/test_bounds.py
python experiments/certify/shared/verify.py
~~~

The first command exhausts tiny calendars. The second recomputes lower bounds and scores archived witnesses without the full optimizer. It rewrites certificates.csv and endpoints.csv. To regenerate the audit in a scratch copy run audit.py, summarize.py and verify.py in order using the same path prefix. The [frozen plan in Chinese](PLAN.md) and [hash](FREEZE.txt) identify inputs and decision rules. These historical panels had already been examined.

## Why the segment bound works

For unit e let L(X) be its loss of signed margin on block X. The damage on two blocks equals the sum of their single-block damages plus L(X union Y) − L(X) − L(Y). This last term vanishes unless both touch the unit. Fix the inner endpoints of the two blocks. For each unit independently maximize the correction over local lengths, including zero as a possible upper bound. Sum those maxima and the two actual single-block losses. Maximizing this upper bound over legal blocks and subtracting it from the intact gap gives a lower bound. It can be loose because local lengths need not agree. [Implementation](local_bounds.py)

At the published cap it equals the attained minimum in [240 comparisons](certificates.csv) across six detection settings and two utility settings. These share observations. The method still uses common file identities. Neither equality at other budgets nor a speed advantage follows.

## Table guide

- [Methods](methods.csv) and [summary](method_summary.csv) distinguish the original controls (old), worst local loss charged once per intersecting block (span), the same construction after grouping units by UTC day (day) and segment. The original control for utility separates metric components. The independent column instead combines components within each service before taking separate extrema. See [original methods](../RESULTS.md).
- [Factorial comparison](factorial.csv) crosses common versus independent lists with full chain (1) versus primary then terminal (0). In protocols.csv min_diff compares two floors, independent is the conservative bound, low and high are attainable endpoints. File IDs are zero-based. Base is fallback. Scores U and Uplus are in equivalent hours.
- [Weight regions](prior_regions.csv) reuse the [supporting lists](prior/p2_support.csv) and [normalized polygons](prior/p2_intersection.csv). The finite equality points are excluded for strict comparisons. [Two-metric sufficient condition](pareto.csv) · [Nested budgets](budget.csv)
- The shared-list criterion required fewer candidates in both windows plus a recurring newly certified pair with margin at least one hit or 12 equivalent hours. Those two conditions can concern different services. Only the default utility passed. Neither backup depth nor changing the solver passed its shortlist criterion. [Detailed checks](gates.csv)
