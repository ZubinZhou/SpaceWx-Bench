# Records, uncertainty and earlier-feedback decisions

[Design](DESIGN.md) · [Amendments and illustrations](NOTES.md) · [File guide](FILES.md) · [Results](RESULTS.md)

All analyses are retrospective. The five solar and two demand series and prior publications were known. The global information ceiling is 13 December 2026 at 15:09:54 UTC. Earlier dataset ceilings and local decision and training gates still apply. Verification is used after predictions are fixed. A document clock is evidence about that version, with unknown subscriber receipt.

## Solar radio flux

A solar flux unit is 10⁻²² W m⁻² Hz⁻¹. Each issued report supplies three forecasts of observed F10.7 at the nominal 20 UTC reference and a reading. A US decision at 23 UTC uses target days +1, +2 and +3. A Belgian decision at 13 UTC uses days +0, +1 and +2. These define different uses. A lead to the start of measurement would be shorter. The historical intake and calendar details accompany the [source records](RIGHTS.md).

| Panel | Target dates | Complete active triples | Calendar exposure | Verified uses per calendar lead |
|---|---|---:|---:|---:|
| N96, US | 1 Jan 1996 to 31 Dec 2012 | 6,072 | 6,077 | 6,209 |
| B01, Belgium | 1 Jun 2001 to 31 Dec 2012 | 3,356 | 3,358 | 4,232 |
| B13, Belgium | 1 Jan 2013 to 30 Sep 2026 | 4,574 | 4,580 | 5,021 |
| N15, US | 1 Jan 2015 to 29 Dec 2022 | 2,880 | 2,898 | 2,920 |
| N24, US | 1 Jan 2024 to 30 Sep 2026 | 981 | 1,001 | 1,004 |

A complete report needs three active and verified leads. This is a conditional audit. The calendar retains common backups, partial reports and history-only exposure. A missing verification for 22 February 1996 removes one score at each lead. No other D6 target is removed. Every history outside the current exposure is protected. Exposed IDs are referenced by date after checking that the original report ID and its date are one-to-one within each panel. Periods and agencies can share target observations.

Let x be the latest reading, f the forecast and z the eligible reading one, two or three reporting days before the decision for the corresponding lead. The direction rule uses f if (f−x)(x−z) is positive, x if negative and (x+f)/2 otherwise, including when z is absent. Other fixed rules use f, (x+f)/2, x+(x−z)/2 with missing z reverting to x, or x+clip(f−x, −3, 3)/2. Compare each to x. Also compare direction to midpoint and half trend. Missing the current report removes the contrast. Under P a past loss changes later direction and trend uses. Lost prior inputs to an inactive row induce a common backup on both sides. Its contrast stays zero.

For the US fitted controls, use the original 2015–22 and 2024–September 2026 target periods. Keep earlier printed, recent archive-aware and recent printed-time clocks separate. Use annual ridge predictions at the issued precision. Every fit predicts a correction to x. H uses the level x and observation history expressed relative to x. P also uses older forecasts. G omits the absolute level and Q adds older forecasts to G. A plus adds the current forecast. At 69 h there is no older forecast for that target in the three-day window, so P duplicates H and Q duplicates G there. Keep all comparisons. The model symbol P and outage label P are different. The fitted comparisons and later US choices use current-only loss T. Current reports alone are exposed. At inference the fitted models and all historical features remain fixed.

## British peak demand

Use Elexon BMRS national demand forecasts (NDFD) and the initial out-turn (INDO), **Contains BMRS data © Elexon Limited copyright and database right 2026.** Preserve the [licence and notice](RECORD-RIGHTS.md) in copies. A batch contains one day's releases. At 18 UTC, decisions in 2022–25 cover the peak half-hour average demand on GB settlement days +2 through +13. A settlement day needs all 46, 48 or 50 consecutive periods as appropriate. Four incomplete peaks leave 48 unscored uses on the twelve-lead calendar. They remain absent. No emergency or protected reference ever imputes verification.

The protected lagged service has the last earlier forecast for the same peak. Compare the latest forecast and its midpoint with that protected reference. A lost current batch under T reverts to the lagged choice. Under P use the newest available batch for the target, protecting pre-window history. On exhaustion use an eligible same-weekday peak from 21, 28 or 35 days earlier, in order, then 35,000 MW. The entire source day's end and last publication plus one day must precede or equal midnight UTC 14 days before the target. Test all leads, a sparse +2/+7/+13 service, and +2 to +12 with at most two consecutive losses. The last test never needs an emergency prediction. All three expose the same 1,461 batches. The earlier study also suppresses the lagged service. This extension keeps it protected.

For any unverified use the absolute difference in absolute errors is bounded by the distance between predictions. Let B be the sum of maximum such distances over those uses. A complete-label minimum total lies between the observed minimum minus B and that minimum plus B. Divide by the full denominator only for this sensitivity exercise. This is conservative because maxima need not be jointly realizable. Keep per-lead bounds as well.

## Why does a lead lose its advantage first?

Let b be its signed total gain at zero losses. At k losses damage is b minus the worst remaining total. Use at most k, charging one report across all its uses. First loss of strict improvement includes equality. Record initial nonpositivity separately. For every comparison positive at all leads, give each lead the same allowed damage per verified use, the pooled initial mean. This diagnostic changes one threshold. It preserves every prediction and the full damage curve. A threshold that is never reached is recorded separately.

For T, list positive per-release gains in descending order. Divide b by their sum to get the fraction of positive credits that must be erased. Let C(u) be the earliest count at which their cumulative share reaches u. The actual count is C at the lead's own fraction. Move from the short to a longer lead by changing their fractions first or their cumulative curves first. Average the two contributions of each factor across the two orders. The two signed contributions add to the T count difference. Add the P difference minus the T difference to recover the P gap. This accounting has no causal or physical identification.

## Chronology and selection

Decision years are complete if all three scheduled uses exist on every date, irrespective of verification or active forecasts. Year-only and omit-year checks re-optimize over retained complete triples. The excluded year remains available as protected history. An empty year is recorded and its deletion leaves the whole sample unchanged. Separate simultaneous block sensitivity bands for ten nominal short-minus-long differences use the settings in [NOTES.md](NOTES.md). Aligned positive exponential weights allow overlap across archives and preserve paired decisions. Few independent periods, especially in the recent archive, limit interpretation. No interval for an optimized threshold is inferred.

A selector chooses one method across leads by the nominal pooled gain, the worst pooled gain, the smallest worst lead gain, or the worst gain at a stated lead. The portfolio uses the corresponding best candidate separately at each lead. Ties follow menu order. All comparisons keep the same reference for each domain. For two paths, a difference of worst scores can compare different missing sets. We also optimize their difference over a **common** set and report both ends. The same shocks apply to both paths. Historical training feedback remains fixed.

* US targets are grouped by year. Menus in order are x, direct, midpoint, half trend, direction, H, H+, G and G+. Use only complete earlier groups with all three targets and feedback strictly before 00 UTC on 5 December of the preceding year. RSGA supplies report readings and DSD released verification. An empty training history selects x. Evaluate against DSD. In the full and post-initialization paths one report crossing a year boundary counts once. A year-only test has its own schedule and budget.
* GB decisions in each quarter of 2023–25 use the 2022-onward validation calendar through 21 days before the start, inclusive. All eligible peaks must clear the one-day guard. Choose in order hold, update through +2, +4, +7, +10, +13 or midpoint on every lead. Validation and test both use the named contract. A new quarter protects all earlier batches. The maximum number of losses resets by quarter. At 1%, each test quarter permits zero lost batches, although the longer validation period can admit losses. Aggregate totals and counts before taking the minimum across leads.

The primary solver uses positive-gain sorting, three-bit histories or trailing loss runs. The independent solver moves solar history edges to the earlier date and reverses time, or conditions demand on the incoming run. It reconstructs separate inputs, verifies all grid curves, named masks, cutoffs, selectors and costs. See [the field guide](FILES.md) for exact entry points.
