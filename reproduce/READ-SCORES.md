# Check the focal scores without installing the benchmark

Download [read_scores.py](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/main/reproduce/read_scores.py) and the [Evidence ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/864f90935c5c2e24e822b41e260d6ad249f816ec/companions/increment/paper/SpaceWx-Bench-Evidence.zip) into the same directory. Keep the archive closed. With CPython 3.11, run

```sh
python -IBS read_scores.py SpaceWx-Bench-Evidence.zip
```

The single script reads CSV and JSON members in memory. It imports only the Python standard library. It checks the outer digest before reading any record. It does not run code from the archive, call a provider, load an executable model or fit a regression. The checks on the [full article](ARTICLE.md), [resampling and timing](radio_entry/README.md) and [original D2 measurements](COVERAGE.md) remain available separately.

| File | SHA-256 |
| --- | --- |
| Evidence ZIP | `18b3c7515f4e5cbcb42d3d60c0be7ca1effa12babcf5873765e763588afb6bc1` |
| read_scores.py | `fb6c7a0af3d411c8bd138a2eef58c23cc33a2e4a4107142162238acb0e7e5807` |

## How to interpret the output

**Geomagnetic disturbances.** The checker reads only yearly rows from `strata.csv`. It combines four disjoint coverage states in each year from 1975 to 2025, using the target count in each cell. These are rounded tree scores for the 48 to 24 h update. The unit is 1,000 times the Brier score.

- `d2.occupancy.complete.difference` is Dst minus wind. A positive value favors wind. For complete inputs the value is about +0.008. The two scores are close.
- `D_given_W` and `W_given_D` compare the joint model with each single update. Both reduce loss on these complete histories by about 5.8.
- `early_signed_percent` divides the signed 1975–96 sum by the full signed sum. Cancellation can produce percentages outside 0 to 100. This descriptive ratio cannot attribute the difference to missing inputs alone.

**Radio flux.** The reader reconstructs the 23 UTC decisions from the report, file history and individual prediction fields. It applies the archived parameters to the resulting inputs before opening the reference predictions or DSD verification rows. A missing current pair triggers identical fallback. In `d6.results` choose `21`, `45` or `69`. The unit is sfu.

| Key | Interpretation |
| --- | --- |
| `mae` | Scheduled absolute errors for each service. At 21 h the augmented H has MAE 8.518, above carrying the observation forward at 7.714. |
| `delta` | MAE with the current forecast minus MAE without it. H uses observed history. P also has previous issues. G and Q use the observation as a fixed offset and omit its level from the predictors. |
| `fixed` | Change only the current number in a fitted rule, from the most recent eligible older number to the new one. Missing or repeated numbers contribute zero. |
| `earlier_given_current` | Add previous issues to a model with the current field. The joint intervals for these four estimates include zero. |
| `train` | Numbers of eligible pairs before the three training cutoffs, after verification release. |

At 69 h there is no earlier issue of this target. P coincides with H and Q with G, so those duplicate pairs are counted when comparing with the published prediction files but omitted from `delta`. No earlier-number effect is defined.

## Check the archived regression coefficients

For each annual split, lead and model arm, the script reconstructs the training population and verifies the retained columns, means and population standard deviations. Let Z contain the standardized training features and r be the verification minus the fitted value. The objective penalizes the sum of squared slopes by 10 and leaves the intercept free. The script checks that the residual sum is zero and that the inner product of each Z column with r equals ten times its slope.

The 72 parameter records include duplicate specifications at 69 h. Across 1,476 scalar equations on the two tested systems, the largest absolute residual was below 1e-8. This establishes numerical consistency with the specified training objective and eligible rows. It cannot establish how the specification was chosen, recover actual arrival times or make the historical sample unseen.

The [two-platform results and fault cases](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/reader) include the full output. To run those tests too, save [test_read_scores.py](test_read_scores.py) next to the script and use a new output filename.

```sh
python -IBS test_read_scores.py SpaceWx-Bench-Evidence.zip checks.json
```

The tests include a one-unit change to a training label. It leaves the published coefficients, reference predictions and training row count untouched. The equation check detects the inconsistency. The edits are applied to in-memory copies only.
