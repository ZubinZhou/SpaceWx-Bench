# Prospective C1 pilot

**Withdrawn on 12 December 2026, before the first scheduled issue.** The observation and forecast jobs were stopped at 11:00:23 UTC. The forecast ledger contained zero predictions, verified targets or paired scores. The pilot contributed no outcomes to the historical benchmark. The protocol below documents the original registration. [Withdrawal record](withdrawal.json) · [Registered version](https://github.com/Jokerzhouzhibin/space-weather-forecast-bench/tree/9d3076c4ff4ecaa6ef6607a74770b60e9b676e1e/prospective/c1-v1)

The question is whether three fixed historical Wind forecasts can be issued with inputs actually received on time, and how they compare on the issues that can be verified. The study targets the Wind/MFI hourly magnetic-field magnitude beginning 72 hours after issue. The historical four-fold table is a separate result.

## Cohort and clocks

The registered [roster](issues.csv) contains 54 dates at 00:00 UTC, every 48 hours from 13 December 2026 through 29 March 2027. The last target hour begins at 00:00 UTC on 1 April 2027. Beginning with the first receipt of a complete verifying hour, the first admissible finite Wind/MFI value is frozen. Each target has 90 days after its bin closes to become available. The last deadline is 01:00 UTC on 30 June 2027.

Collection reads the exact publisher bytes, stamps completed receipt in UTC and stores a digest and source locator. First seen means first witnessed by this collector at its polling frequency. Provider archive stamps, network failures and later revisions are recorded separately. Only evidence available when prediction starts can enter the forecast. Forecasts are saved in the 15 minutes preceding issue. A post-write timestamp must precede the registered issue time. Unwitnessed or late outputs are counted as missing. A missed run stays in the denominator.

| Method | Forecast inputs |
|---|---|
| wind_ridge96 | Registered 2026-fold Ridge with 24 hourly lags of four Wind variables |
| wind_real | The same Wind history, plus original visible AIA intensities and the two frozen project encoders |
| wind_flat | The same Wind and AIA windows, with normalized visible intensities flattened within each frame and channel |
| train_mean | Constant mean Wind target from the final fold's 1,824 training issues |
| rtsw_last_hour | NOAA primary upstream magnetic-field magnitude in the hour beginning at issue minus 2 hours |
| rtsw_24h_mean | Mean of 24 qualified NOAA hourly magnitudes, from issue minus 25 through minus 2 hours |

The original lags use the Wind/MFI magnitude and GSM Bz and the Wind/COHO speed and density. The image methods additionally require exact AIA inputs and a 16-frame history under the frozen visibility and time rules. The NOAA predictors use the active upstream spacecraft, quality flag zero, and at least 45 distinct valid minutes per hour from a single spacecraft. Minutes with conflicting observations across received versions are discarded. They are alternate predictors of the same Wind outcome. The verification target always comes from the native Wind archive. [NASA Wind products](https://wind.nasa.gov/data_sources.php) · [NOAA real-time solar wind](https://www.swpc.noaa.gov/products/real-time-solar-wind) · [Historical encoder and readouts](https://github.com/Jokerzhouzhibin/space-weather-forecast-bench/tree/f5d54748b23f06142b39d54e815a631cca36fd79/companions/c1-spatial-control)

## Analysis

Report eligible and elapsed issues, on-time forecasts, available targets, pending and expired targets, paired counts, and abstention reasons. Compare RMSE and MAE on exactly common issues. The signed paired RMSE difference uses the first method minus the second. The predefined pairs and the three-way intersection of the original arms appear in the [protocol](protocol.json). Empty intersections have undefined scores. The 54 dates span roughly four solar rotations, so score differences and absolute errors are descriptive.

The two image encoders, all Ridge fits and the scalar constant are frozen before the first prospective issue. The [registration](registration.json) records SHA-256 identities for code, method assets and protocol. Raw incoming snapshots, prediction receipts and the manuscript are stored with the project. Historical reference predictions do not enter the prospective estimates.
