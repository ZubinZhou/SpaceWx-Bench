# Native and D2 checks

Frozen 2026-12-19 at 18:15:41 +08. Historical inputs only, public checkout 0425566b0d8ec440008810e04f659b345959eb4e. The V6 test windows and original outcomes are known. These are supplementary comparisons.

R1 uses the same 2023 clipped ridge fits, 2024 tuning and 5% joint cap. On each of the 9648 decisions replay the native map even without a bulletin. First freeze both published lead cutoffs, then choose cutoffs by the original rule on the corrected validation path. Keep Bulletin and Combined unchanged. Reproduce Table 4 and the observed IEM slot gaps. Compare hits, false hours, Brier, U48, 18/8/17 overlap, eligible and missing contributions. Intervals are conditional paired 27-day draws with fixed events. Check invariance to missing slots and preserve event identities and notice.

D2 freezes issued predictions. Compare iTransformer, PatchTST, channel attention if traceable, MagNet adaptation, DLinear, LSTM and tree references. For univariate models use the history ridge, for multivariate use task ridge. Also show all against task ridge. Check pooled 8760 losses against the original scores before using the fixed 5841 overlap, 5328 native complete and 4353 retained. Report differences by year, both seeds where applicable, 2000 paired 28-day draws within issue year, and sensitivity outside the 17 strong storms. No new tuning on test, no replacement if a published forecast cannot be verified.

Usability work covers a single-call prediction scorer and full replay path, local input checks and calendar preparation, seven-task references and evidence links. Preserve submission sources and the live migration.
