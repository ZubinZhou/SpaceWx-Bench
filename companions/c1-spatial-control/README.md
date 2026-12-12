# C1 frozen solar-image control

Download and unpack the [complete C1 companion](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/releases/Space-Weather-Forecast-Benchmark-C1-images-v0.1.zip) and follow its README. It contains the AIA and Wind acquisition code, projection and encoder code, two project-trained frozen checkpoints, the fold-specific fitting and scoring entry point, and verification records. Its SHA-256 is `85efe0fbf6f2f06c495ed0e8139905c09f189df41bc30ccb708e4a9b0448d612`. The core protocol is pinned to [v1.1.0](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/tree/v1.1.0).

| Method | Common C1 issues | Pooled RMSE (nT) |
|---|---:|---:|
| Wind only | 491 | 4.6714 |
| Wind and original images | 491 | 4.5344 |
| Wind and mean-flat images | 491 | 4.5355 |

Over four chronological folds, flat minus original RMSE is +0.0011 nT. Its 95% paired interval using 27-day blocks is [−0.0287, +0.0273] nT. The [full numerical checks](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/companions/c1-spatial-control/acceptance.json) include individual years, a leave-2025-out comparison and both block schemes.

For C1, C2 and the two C5 forecast directions, see [issuance, truth availability and matched scores](coverage/README.md). The [26-row table](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/companions/c1-spatial-control/coverage/denominators.csv) and its reconstruction script use the registered public replay outputs.
