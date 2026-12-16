# Evaluate another forecast

[Start](README.md) · [Proof](THEORY.md) · [Field guide](FILES.md)

Use the NumPy environment described in the README. Choose a cost, reference and recovery rule before comparing scores. Positive gain means lower loss than the reference. All weights and the minimum improvement use rational arithmetic. Do not tune on the test outcomes.

## Try two matched examples

```sh
python -IB weights.py --csv examples/one.csv --contract T --budget 1 --shares 3,1
python -IB weights.py --csv examples/two.csv --contract T --budget 1 --shares 3,1
```

The first `center_worst.exact` is `1/12`, the second `-1/12`. Remove `--shares` to start from equal shares. Both then improve on the reference. See [why this works](THEORY.md).

## Verify a historical point

```sh
python -IB weights.py --panel N24 --scope triples --contract P --budget 98 --shares 3,1,1 --out example.json
python -IB weights.py --panel N24 --scope triples --contract P --budget 98 --shares 1219,494,494 --out tie.json
python -IB weights.py --panel N24 --scope calendar --contract T --budget 100 --floor 1/10 --out margin.json
```

The first test fails with a negative worst gain. The second ties exactly. The third asks for an improvement greater than 0.1 sfu. This is a user-specified illustration, with no claim about operational costs. Use new output paths. For the other published D6 direction panels choose N96, B01, B13 or N15. The six rates are in the viewer. The command takes a whole number of releases, including zero.

## From issued points to an evaluation

The separate [standard-library adapter](examples/attach.py) reads only the predictor ledger to emit forecasts. It recreates the fixed direction rule to give a known answer. To plug in another method, replace the `generate` function in a copy with a model using only information available by the same deadline. Fit and freeze it on allowed earlier data. Preserve the complete keys, units and clock. Keep a hash and an audit of training and source times.

```sh
python -IBS examples/attach.py issued.csv
python -IBS examples/attach.py gains.csv --from-forecast issued.csv
python -IB weights.py --csv gains.csv --contract P --budget 100 --scale 2 --common 21,21,21 --out independent.json
```

The first file has 2,949 active predictions. `release` is an ISO issue date, `hours` the lead, `asof` the ISO UTC cutoff ending in Z, `point2` twice the point prediction in sfu, and `no_prior2` twice the point prediction when the linked prior is missing. When there is no prior the predictions must match. The second command joins to frozen verification, rejects missing, duplicated, extra or late entries and emits a rectangular ledger with 3,003 positions. The adapter adds 21 verified common fallbacks per lead to the denominators in the last command. The requested budget is 100 of 1,001 reports. Verify `redistribution = 31/103` and the 21 h `final_share = 55/103`. A timestamp check cannot certify which inputs an external model actually read. This adapter fixes the existing current-loss fallback and the single linked historical input. A model with different dependencies needs another adapter and an appropriate solver.

## Generic ledger

Supply one UTF-8 CSV row per **exposed** release and lead. Each date is a single release ID. Sort by date or let the reader do so. Include zero contributions for positions without a score. Missing a report affects all its uses together. If a deployment has multiple releases per day, first build a faithful index with one distinct ordered key per release. Preserve a map back to real publication times. Never merge editions that can fail independently.

| Exact column | Meaning |
|---|---|
| `release` | Unique ordered date for the report, `YYYY-MM-DD`. It can recur across leads. |
| `lead` | Positive integer. All rows use one common unit, such as hours. |
| `verified` | 1 for a verified use, 0 for an unscored position. Zero requires all listed gains to be zero. An unscored report can influence later uses. |
| `gains` | Signed integers, with alternatives separated by `\|`. Use the same positive integer `--scale` throughout, e.g. 2 for half-unit precision. |
| `history` | For P only, the date ID of a linked prior release among the preceding three exposed IDs. Otherwise leave empty. |

Use `--common` for extra verified, unexposed uses whose gain is **always zero**, in ascending lead order. Each lead must have at least one verified use. The archive needs to retain the pinned schedules, source clocks and alternatives from which gains were computed.

| Contract | Gains supplied per use | Missing behavior |
|---|---|---|
| T | One integer | Missing current releases give zero gain. History is available by the next decision. |
| P | One integer, or `usual\|prior-missing` when `history` is supplied | Losing the current release gives zero. A lost prior changes the gain of a served release. |
| runs | `usual\|one\|two\|…`, same depth on all rows | Gain depends only on the length of the trailing run of missing releases, saturated at the last supplied value. Optional `--cap 2` forbids longer runs. Encode protected earlier history at the left boundary. |

A ledger with multiple dependences on nonconsecutive releases, revised training after an outage or any other unsupported state must be reformulated. The legacy ordered-candidate scorer in the [records study](https://github.com/ZubinZhou/SpaceWx-Bench/tree/9838b71f862727a5a74be186bac2d9c567f853fa/experiments/records) handles other patterns and small exhaustive queries.

## Read the output

* `center` gives normalized priorities. The default weights verified uses equally. `--shares` accepts nonnegative relative weights in ascending lead order with a positive sum.
* `center_worst` gives an admissible worst set, signed integer totals and the exact weighted gain per use. Multiple sets can attain a minimum. `strict` requires this gain to exceed `--floor`, which defaults to zero.
* `status` is `fails` if the center fails, `all` if every weight passes, and `mixed` otherwise. `redistribution` is the smallest fraction that can fail when redirected from the center to any distribution. It is zero for a failing center and null for a full pass.
* `individual` records each lead. At a boundary, `redistributed` is the fraction moved and `final_share` the resulting weight on that lead. `final_weights` and `witness` can be checked by another call. Output decimals are rounded displays. Use the exact fractions for decisions.

Work per scalar query is O(n log n) for T. The history or run dynamic program uses O(n k s) time for n releases, k allowed losses and s states. The score needs O(k s) working storage. Direct traceback adds O(n k s) storage for history or O(n k) for runs. The parametric search can require multiple queries. Very large denominators or integer gains can exceed the guarded array range. The code refuses unsafe fixed-width arithmetic. It does not silently approximate the input.
