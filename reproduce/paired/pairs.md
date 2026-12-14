# What does the second update still add?

Exploratory secondary analysis. The previous results, including all marginal model scores, the D2 coverage comparisons and five D6 gains, are already known. Set the following comparison and its full inference families before computing the new intervals. This file is a design record, not an independent preregistration. No new data, no new fits and no changes to existing results, services or plans.

## Four alternatives at the same decision

Use the specified base 0, the base plus input A, the base plus input B, and the base plus both AB. In each comparison use exactly the same roster, response and scoring rule. For lower loss L report the following seven contrasts.

* A0 = L(A) - L(0) and B0 = L(B) - L(0).
* A_given_B = L(AB) - L(B) and B_given_A = L(AB) - L(A).
* interaction = A_given_B - A0 = B_given_A - B0. A positive number means that the second marginal improvement is smaller on this loss scale, or the deterioration larger. Do not interpret this as a property of the underlying information, causation, statistical independence or equivalence.
* both = L(AB) - L(0) and choice = L(A) - L(B).

Recalculate every risk after each bootstrap draw, including both square roots in an RMSE difference. Keep the previously specified models and any shared fallbacks fixed. Reuse the resampling weights within each family. Use 10,000 draws and the empirical 95th percentile of the maximum absolute centered error divided by each contrast's bootstrap standard deviation. Include the unadjusted percentile intervals. If a standard deviation is below 1e-12 flag and exclude the unstudentizable comparison. Refuse a zero denominator. State the family explicitly. Report the extrema over all leave-one-target-year-out averages using fixed forecasts. The family controls do not adjust for selection of the questions.

## D2

Use all 51 full target years and separately the complete and incomplete strata of the 48 h and 24 h windows, irrespective of the 72 h window. 0 keeps the 48 h history. A supplies new Dst and B supplies new wind. Both include the absence indicators implied by each learner. Use all three learners in their standard form, Dst and Kp RMSE and both event Brier scores times 1,000. Re-pool the published annual loss sums over eight missingness states, without averaging stratum scores. Jointly cover all 3 x 3 x 4 x 7 = 252 contrasts, resampling 51 whole years with replacement, seed 141324. Give the two pre-existing eras 1975–96 and 1997–2025 and January–September 2026 separately as descriptive checks. Coverage of an unacquired window is unknown. Do not use it to route a prediction.

## D6

Here 0 contains today's flux and past measurements. A offers earlier predictions for the same target. B offers the matching prediction from today's report. The four cells are H, P, H+, P+ in that order, or G, Q, G+, Q+ for fixed-offset regression. Use all 1,004 scheduled dates for each lead. Use the same release and fallback rule even for a model denied a field. No earlier target-specific forecast exists at 69 h. Verify the equality of the duplicate arms and report the change there separately without treating them as additional tests.

For MAE in sfu use one family of 2 leads (21 and 45 h) x 2 specifications x 7 = 28 contrasts. As in the published analyses, use January-anchored blocks of 28 and 56 days within year with the short last block retained. Use target alignment and issue-date alignment in separate calculations. For issues attach the final three days of 2023 to the first 2024 block. Use seeds 141464 by issue and 141324 by target. Include annual slices descriptively. The measured gain from an older prediction conditional on the current prediction is not a test of backing up a missing current file. Do not extrapolate to a future solar cycle.

## Verification

Use only the previously released archives. Verify all identities, schedules and label times. Recompute point contrasts by a separate implementation from the published subgroup and prediction records. Check the bands by a different aggregation of the same resampled units. Keep adverse estimates, zeros, calendar dependence and all diagnostics. Avoid simultaneous interpretations across families, scales and choices of block. Failure of a conditional interval to exclude zero cannot establish that the input is redundant.
