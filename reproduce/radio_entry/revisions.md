# What did the changed number contribute?

Exploratory diagnostic using sealed D6 predictions. We have inspected the earlier scores, the four alternatives and the first 2024 report (its prediction matches the preceding prediction for this target). We know the direction of the gains from adding the current forecast to P and Q. This plan precedes scoring the decomposition. There is no new test period or evidence of actual receipt. No learning, model search, substitution of verification data, or modifications of the historical panel.

## Common roster and arithmetic

For 21 h and 45 h separately, retain every one of the 1,004 target dates. At the 23 UTC decision, take the most recent earlier **origin date** whose eligible RSGA already supplies a forecast of this exact target. Use old1, else old2. This earlier forecast need not have arrived before yesterday's deadline. Use only files eligible by the current decision. The current observed flux x is available to both arms on a valid pair. If the pair is missing, use the original common fallback on both sides. At 69 h there is no previous issue of this target. Verify its absence. Do not form a new 69 h test.

Partition into four mutually exclusive states in this order.

1. No current pair.
2. Current pair, no earlier prediction.
3. Current and earlier forecasts with equal forecast values.
4. Current and earlier forecasts with distinct forecast values.

States are for reporting after issue. They are not an advance policy. Publish support, mean absolute size of a revision, contributions on the full denominator and means within state where defined, with full results and the three year slices.

For each model admitting earlier issues (P or Q), let B be the base prediction, N the prediction fitted with the current field, and T the augmented rule with just that field set to the earlier number at inference. Keep the current observation, all earlier inputs, missingness, coefficients and scaling unchanged. This is a sensitivity to the value in a slot, not a retrained service or a claim that the earlier report is today's report. On pairs without an earlier prediction set T = N so that the numerical contrast refers only to the common support. On a missing pair set T = N = B = the fallback. For each scheduled key and its absolute error l,

    l(N) - l(B) = [l(N) - l(T)] + [l(T) - l(B)].

Use the slope on the step f - x divided by its training standard deviation to reconstruct T. Verify this using full predictions with a separate implementation. The first term is the fixed-rule effect of replacing an actual prior number. The remainder includes the refitted coefficients, the use of a repeated value and the cases with a current but no previous forecast. It cannot be read as a separate information source. Also compare the two issued numbers directly, and their respective midpoints with x. For these two comparisons use zero difference unless both forecasts are eligible. Provide a direct comparison on common support as a descriptive rate alongside the scheduled difference. A negative value always favors the current field.

## Uncertainty and checks

Analyze 16 changes together. At each of two leads include direct replacement and midpoint replacement, plus for each of P and Q the original change, numerical replacement and remainder. Use the same 10,000 draws, by target date and also by common origin date, within-year January-anchored 28 and 56 day blocks. Use seed 141464. Attach the final three decision dates of 2023 to the first block of 2024. Use the max absolute centered deviation divided by each contrast's bootstrap standard deviation. Report the separate joint 95% family per alignment and block size, pointwise intervals, and the range when dropping any one target year. A standard deviation under 1e-12 gives no joint band. Keep zeros in the scheduled means. An unavailable period or stratum has no conditional average. Verify totals against earlier public scores and report any sign or ordering instability. Do not turn a conditional interval into a test of a physical source or of the forecaster's intent.
