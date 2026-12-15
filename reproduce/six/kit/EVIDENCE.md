# What the six-task checks establish

The studies are retrospective. The [initial design](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/DESIGN.md), [follow-up](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/FOLLOWUP.md) and [final checks](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/STRESS.md) were developed in that order with earlier results available. They share historical targets. They are not independent test samples. Keep the 2026 prefix separate wherever specified.

| Task | What to inspect | A limit that changes the interpretation |
|---|---|---|
| D1 · Wind | `second/wind_service.csv` and `final/stress_bands.csv` | Only 42 scored issues provide first coverage. Their contribution falls from 0.592 to 0.062 nT² with a stronger backup. Additional plasma gain alone is fragile to the comparator and Monte Carlo rank. |
| D2 · geomagnetic indices | `earlier/evidence.json` and the [earlier research record](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4edda84f394ad9eabc66e0a3a1aa0be8c4f558e0/reproduce/submission/RELEASE-20261215.md) | 96.7% is a signed contribution to the net tree occupancy difference. Whole-year uncertainty includes zero for the pooled tree entry contrast. |
| D3 · wind speed | `final/fractions.csv` and `final/absolute.csv` | Replace just the reading under the old map to separate two changes. Bounds on the stricter service depend on the loss and speed support. A half update on Orbiter loses its guarantee if the support widens. |
| D4 · Kp | `second/kp_events.csv` and `final/phase_warnings.csv` | Using the full profile increases average error versus the same forecast's daily mean. Warnings increase too. The equal-count rotation check does not show consistent timing skill. |
| D5 · flare probabilities | `final/shared.csv`, `final/utility.csv` and `final/fractions.csv` | The common strict interval is open and specific to 2023–25. Sampling bands for both endpoint gains and their difference cross zero. X-class peaks proxy R3+ and cannot verify actual reception outages. |
| D6 · radio flux | `earlier/lineage.json`, `earlier/evidence.json` and `earlier/rules/` | The old score table reports after minus before. The new main table reports gain. The checker verifies all 22 sign conversions without changing the before and after scores. Further benefit from continued fitting remains uncertain. |

In this table the initial, second and final directories are under `study/reported/` in the audit output. `earlier/` is a sibling of `study/`. For the full mapping see [table keys](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/TABLES.md) and [all additional results](https://github.com/ZubinZhou/SpaceWx-Bench/tree/921fc68f6a14cd3ef5465f0f069eca12176c2866/companions/fractions/reported).

## Three different checks

1. A verification range varies allowable outcomes on the fixed schedule. For squared loss, sum the coefficients of all uses of one target before taking its endpoints. For repeated targets the absolute-loss calculator accepts concordant directions and rejects opposed revisions.
2. Sampling bands vary blocks or whole target orbits with the observations fixed. The added analyses use a 174-position family at each block length with 154 supported positions. These bands do not cover refitting, selective formulation of questions or behavior on unseen dates.
3. A file-delay certificate varies a single delay per report across all its uses. The 230-file reversal requires the specified ten fixed-model comparisons, the archived timestamps and an extra-delay cap of 3,542 seconds. It is a worst case. No probability of such an interruption is estimated.

## What is reproducible

The audit uses two immutable modules, [Submission](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/2e7c32eb8b0b63f64609a5d8f0fa5bfe4d550567/companions/increment/joint/submission/SpaceWx-Bench-Submission.zip) and [Fractions](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/921fc68f6a14cd3ef5465f0f069eca12176c2866/companions/fractions/SpaceWx-Bench-Fractions.zip). The version guide pins the paper and release. All inputs retain their original cutoffs. No new targets are added. Scripts read local files. The new display check rebuilds eight tables and one vector drawing, verifies selected numerical statements and enforces agreement of the three issue schedules with the earlier release. Other tables retain the earlier bytes, except for the documented D6 orientation change.

In replay mode the same package checks the numerical outputs and recomputes the bulletin results and interval combinations. The complete grouped and original-data paths are described in [replay notes](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/REPLAY.md). Restricted input bundles, original observation versions, data-vendor infrastructure and receiver logs are not included. Grouped sufficient statistics cannot be inverted to recover a complete original edition. If sources change, publish new scores under a separate version.

The clock rules permit historical simulations and archive comparisons. They do not show that particular measurements, revisions or labels reached a real user. The packet tests, separate implementations and platform comparisons were run by the project.

## Inherited artwork

The vector plot `figures/joint.pdf` previously opened an empty text object with an unembedded default font. The six-task source removes that unused setting and resource. The drawing and the text are unchanged. The checker pins both versions by SHA-256. The author-side comparison used all text positions and pixel equality at 72, 144, 300 and 600 dpi. The earlier archive is intact.
