# Experiment workflows

**When Do Forecast Updates Help?** · [Paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/alerts/SpaceWx-Bench-KDD-2027-preview.pdf) · [Reproduce](alerts/README.md) · [Six tasks](decisions/START.md) · [Try a model](decisions/README.md)

Would a second observation help? Which predictions fail together when one bulletin goes missing? Do extra detections survive the same false alarm budget? SpaceWx-Bench retains the predictions due, available input versions and backups so these changes can be scored on the same targets.

[Compare two storm definitions and shared outages](decisions/RESULTS.md) · [Equal false positive rates and spacecraft coverage](alerts/METHODS.md) · [Checks](alerts/platforms.json)

## Previous release and numerical archives

**Does the more accurate service gain more from a wind update?** [Compare seven services](models/README.md) · [Offline analysis](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/models/SpaceWx-Bench-Models.zip) · [Previous review edition](https://github.com/ZubinZhou/SpaceWx-Bench/tree/8597e1b4e1c785131a9b874c7a04da813c2c1fcf/reproduce/records/access/edition)

**D2 tutorial.** [Run the example, score a new model or reconstruct the tables](access/README.md) · [Offline study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e96093190d9f6a90f626e4c2c67ab61d6630cc07/companions/access/SpaceWx-Bench-Access.zip) · [Previous paper](../reproduce/records/priorities/README.md)

[Paper and checks](../reproduce/records/models/README.md) · [New forecast feeds](records/TOOL.md) · [Selection and time split](records/DESIGN.md) · [All results](records/RESULTS.md) · [Source terms](records/RIGHTS.md)

**Run the prior article.** Extract [the article kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/models/SpaceWx-Bench-Review.zip). See the [commands and three numerical packages](../reproduce/records/models/README.md), [reference receipts](../reproduce/records/models/verified.json) and [preceding article](../reproduce/records/review/README.md).

**Change one assumption.** [Score a new CSV](../reproduce/records/access/SCORING.md) · [Test other lead weights](../reproduce/records/horizon/SCORING.md) · [Remove a report key](../reproduce/records/access/join/README.md) · [See negative results](../reproduce/records/horizon/RESULTS.md)

**Before requesting a worst case.** The ordered-forecast scorer can replay specified missing IDs even when sources interleave. With up to 14 exposed reports it can enumerate the worst set. Above 14 it needs NumPy and each nonzero interaction must span consecutive releases in time order. The limit concerns the whole exposed roster, even if the budget is two. [Check your case](../reproduce/records/leads/SCORER.md)

[Post-hoc D6 check](../reproduce/records/leads/README.md) · [Full sign grid](../reproduce/records/leads/GRID.md) · [GB reference assumptions](../reproduce/records/leads/SCORER.md#which-electricity-service-has-a-backup). Pool all leads before optimizing to evaluate a combined service. Evaluate each lead separately for a horizon-specific decision.

[Which old values can I discard?](../reproduce/records/paper/ARCHIVE.md) Compare an outcome-free retention plan with a scored test for two candidate archives. [Grouped deletion](../reproduce/records/paper/BASELINE.md) gives a simple comparison under disjoint release effects. [Overlapping backups](records/METHOD.md) are tested on five solar panels and one external GB electricity calendar. The [release chronology](records/README.md#what-was-fixed-when) distinguishes the initial design, a failed join, corrected validation and exploratory follow-ups.

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link, including in adaptations, and require the same attribution and onward requirement in further sublicences. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalog](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Preserve source notices in both components.

## Earlier six-task edition with alternative histories

[Earlier paper and replay](../reproduce/transfer/history/README.md) · [How late reports enter history](../reproduce/transfer/history/kit/HISTORY.md) · [Transfer across archives](transfer/README.md) · [All comparisons](transfer/RESULTS.md) · [Time and version assumptions](transfer/METHODS.md) · [Submit predictions](transfer/ADAPTER.md)

Use the [standing schedule and source rules](transfer/DESIGN.md) and [clock diagnostic](../reproduce/transfer/history/kit/CLOCKS.md) to distinguish issuance, archived versions and subscriber delivery.

## US regressions and model selection

[US article and replay](../reproduce/action/README.md) · [Service decisions and historical clocks](action/README.md) · [Methods](action/METHODS.md) · [Findings and limitations](action/RESULTS.md) · [Submit predictions](action/PARTICIPANT.md)

For the stronger, distinct question of reversing ten rankings together see the [timing controls](audit/README.md), [independent resampling](audit/REPLAY.md) and [bulletin participant guide](audit/PARTICIPANT.md).

## Earlier studies and components

[Six-task study and reproduction guide](../reproduce/six/README.md) · [What the audits verify](../reproduce/six/kit/EVIDENCE.md)

[Partial updates for Wind, transfer, planetary Kp and X-class events](fractions/README.md) · [Fraction certificates](fractions/CERTIFICATE.md) · [All four analyses](fractions/RESULTS.md)

[Common delivery histories, adaptive blending and historical verification](joint/README.md) · [Bring your own comparison](joint/METHOD.md)

For the forecast update study use the [task and timing guide](../docs/UPDATES.md), [templates](../benchmark/update-tasks.json), [submission examples](../reproduce/PORTABLE.md) and [full replay](../reproduce/UPDATES.md). The [peak Kp task](outlook/README.md) is a compact example of three successive deadlines. The [Kp probability task](replication/README.md) combines issuable model and bulletin predictions for the same bin with a fixed calibration cutoff.

For the earlier study start with the [75-table replay](../reproduce/VERIFY.md) and [complementary checks](../reproduce/STUDIES.md) to run the CPU studies in one environment.

Each workflow describes its registered forecast origins, reference forecasts and paired score. Use the [release downloader](../reproduce/README.md) for inputs stored in fixed public archives.

| Experiment | What it checks |
|---|---|
| [Calendar selection](calendar-selection/README.md) | Which incomplete issues have verification and how much each group matters |
| [Model and fallback study](coverage-robustness/README.md) | Effects of switching the model, issuance rule or shared fallback |
| [Training support](training-coverage/README.md) | How adding earlier incomplete histories changes service and fallback comparisons |
| [Wind temporal test](wind-history/README.md) | D1 with earlier windows and a matched recent fit |
| [Dst temporal test](dst-history/README.md) | D2 across 13 earlier test years and the recent bridge, with event diagnostics |
| [Strong Dst hours](storm-grid/README.md) | The 69 grid targets, 210 hourly targets and 18 storm minima in the two image folds |
| [Absolute loss](absolute-loss/README.md) | MAE without a cap on missing outcomes and the consequences of changing the validation loss |
| [Dst quarterly selection](dst-history/decision/README.md) | How choosing on shared dates or all dates changes subsequent service errors |
| [Mission and time transfer](time-transfer/README.md) | D3 issuance phase, shared missing speeds, and three-service winner sets |
| [Dst delivery stress test](dst-history/decision/delivery/README.md) | Same model outputs with additional forecast delivery failures |
| [D3 instrument archive](time-transfer/parent-archive/README.md) | Whether the parent observations can fill the 52 missing targets that affect this AR comparison |
| [One-verification decision test](review-intervals/README.md) | Whether any single measurement could settle first place and how to choose a time across D1, D2 and D3 |
| [D3 review priorities](time-transfer/review/README.md) | Which one-hour verification can reduce uncertainty, and when that settles first place |
| [Coverage masks](coverage-masks/README.md) | How observed forecast gaps and matched masks change the D1 and D2 comparisons |
| [Scalar fallback](scalar-fallback/README.md) | The full-roster score when a scalar reference fills unavailable Surya forecasts |
| [Next-day Ap](ap/README.md) | Australian and US forecasts at two deadlines, disputed entries and 2,397 matched products |
| [Independent MagNet replay](magnet/README.md) | Matched scores, coverage bias and fallback in an external Dst +1 h task |
| [D1 spatial control](c1-spatial-control/README.md) | AIA spatial information versus a mean-flat control at the same forecast times |
| [D3 input gaps](c5-input-gaps/README.md) | How incomplete spacecraft history affects paired, orbit-weighted forecast comparisons |
| [D3 missing verification](c5-missing-truth/README.md) | What the registered comparisons can establish without future verification for every issue |
| [Registered Surya replay for D1 and D2](surya/README.md) and [source audit](surya/audit/README.md) | The representation, fold-specific readouts, source clocks and scaling checks |
