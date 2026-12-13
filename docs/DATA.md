# SpaceWx-Bench data guide

[Public metadata](../benchmark/datasets.json) · [Forecast submission](../reproduce/CALENDAR.md) · [Train a model](../examples/fit/README.md) · [Source versions, data terms and credits](../SOURCES.md) · [Full replay](../reproduce/VERIFY.md)

Each record is a scheduled forecast, including occasions when a sensor failed, the model abstained or the outcome is missing. The main tasks use archived hourly series. The separately scored image studies and two event extensions have their own eligibility rules.

## Inspect without downloading observations

From the checkout root, run `python -B reproduce/dataset_catalog.py` with Python 3.11. It uses only the standard library and checks all four blank templates against the [catalog](../benchmark/datasets.json). Each template contains `issue_utc,target_utc,prediction`. To submit a partial forecast, remove unserved rows and fill each retained row with one finite number in physical units.

| Dataset | Training → test | First and last test issue in UTC | Spacing | Lead | Scheduled | Measured |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| D1 · [Wind field](../benchmark/origins/wind-field-grid.csv) | Wind → Wind | 2023-01-01 00 to 2026-10-14 00 | 48 h | 72 h | 692 | 671 |
| D2 · [Dst](../benchmark/origins/dst-grid.csv) | OMNI2 → OMNI2 | 2023-01-01 00 to 2025-12-30 21 | 3 h | 24 h | 8,760 | 8,760 |
| D3 · [Solar Orbiter](../benchmark/origins/psp-to-solo-grid.csv) | PSP → Solar Orbiter | 2023-02-22 00 to 2025-11-06 00 | 24 h within eligible arcs | 24 h | 522 | 419 |
| D3 · [Parker Solar Probe](../benchmark/origins/solo-to-psp-grid.csv) | Solar Orbiter → PSP | 2023-01-30 00 to 2025-10-28 00 | 24 h within eligible arcs | 24 h | 818 | 349 |

**Spacing** determines when a forecast is due. **Lead** specifies how far ahead to predict. The target is the hourly bin starting at issue time plus the lead. Input windows end earlier. At 00 UTC on 1 January, for example, a 24-hour forecast targets the bin starting 00 UTC on 2 January. Its newest scalar input is the 22–23 UTC bin on 31 December.

## Who is represented?

The input rule here belongs to the strict baseline. A new model may issue whenever its declared inputs support a forecast. Verification requires a valid target. The template population is the sum of all four cells in a row.

| Test | Input pass, measured | Input pass, missing | Input fail, measured | Input fail, missing |
| --- | ---: | ---: | ---: | ---: |
| Wind | 491 | 9 | 180 | 12 |
| Dst | 8,055 | 0 | 705 | 0 |
| Solar Orbiter | 381 | 62 | 38 | 41 |
| Parker Solar Probe | 224 | 44 | 125 | 425 |

Only 349 of the 818 eligible PSP dates have measurements. On 125 of those 349 a strict input filter would also have excluded the issue. Measurements available outside the selected range of heliocentric distances do not enter these counts.

## From source data to examples

Input arrays have shape `[cases,24,channels]`. UTC hourly bins run from `t−25` to `t−2` inclusive, oldest first. NaN denotes an unavailable input. The one-hour margin after the last completed bin is an availability assumption. The clock does not prove actual publication or receipt.

| Task | Ordered input channels | Target | Processing and selection |
| --- | --- | --- | --- |
| D1 | Field magnitude, speed, proton density, GSM Bz | Hourly mean magnetic-field magnitude in nT | Join Wind MFI and plasma measurements by UTC hour. Reject archive fill values, nonpositive plasma variables, negative magnitudes and invalid field samples. Preserve the original 48-hour phase across year boundaries. [Parser and independent audit](../benchmark/issue_grid/d1/audit_roster.py) |
| D2 | Dst, speed, proton density, GSM Bz, field magnitude | Kyoto Dst in nT from OMNI2 | Parse the hourly OMNI2 columns and their missing codes. The test uses every third hour. The last eight potential issues fall outside the target archive. These are provisional Dst indices. [Column dictionary and clock](../benchmark/dst_grid/data-card.md) |
| D3 | Local radial proton speed | Speed in km/s at the test spacecraft | Use complete orbits on one side of 1 January 2023, excluding the crossing orbit. Require the 50-hour window from `t−25` to `t+25` within an orbit. Interpolate the Horizons radius at `t−1.5` hours and require 0.32 ≤ r < 0.80 AU. Apply the archived position checks, density from 0.01 to 9,500 cm⁻³ and speed from 125 to 1,000 km/s. [Geometry](../benchmark/issue_grid/d3/rebuild.py) · [Input filtering](../benchmark/c5/core/build.py) |

Magnetic components and magnitudes use nT, speeds km/s and densities cm⁻³. D1 and D2 strict baselines require every scalar input. D3 strict issuance requires the latest eligible speed, four valid bins among the final six and 18 among all 24. No optional image availability check changes these calendars.

### Training and isolation

The nine [training folds](../examples/fit/README.md) retain their original membership. D1 and D2 fit on registered complete histories with eligible targets. The original training years begin in 2012 and omit the 2020–21 validation period and surrounding buffers. Fit cutoffs are 5 December 00 UTC in the year before testing. Training data do not necessarily extend to that cutoff. D2 training issues are hourly. The [training-support study](../experiments/training-coverage/README.md) varies admission separately.

D3 uses 119 measured training cases on 10 PSP source orbits and tests on six Solar Orbiter orbits. The reverse direction uses 84 training cases on two Solar Orbiter orbits and tests on 11 PSP orbits. The test inputs are recent local measurements on the target mission. Training and prediction must follow the indicated direction. Later annual folds may contain examples from earlier test years. Never pool the training sets across evaluation folds.

After a full run, `python -B reproduce/dataset_catalog.py --calendar .replay/audit/calendar --folds .replay/audit/folds` checks the actual ledgers and splits. For a [single dataset](../reproduce/CALENDAR.md#run-one-dataset), add `--dataset D3` and supply the matching run and folds folders.

## Evaluation and limits

Report the number scheduled, issued, directly verified and jointly verified. Evaluate direct errors on overlap. Then fill abstentions with the stated common fallback and score all measured dates. The main metric is RMSE, with equal issue weights for D1 and D2. D3 weights represented test orbits equally, then measured days equally within each orbit. Recompute weights on each evaluated population. For bounds use the full schedule. State the outcome range and share the same value for each unknown target across comparisons. Resampling uncertainty and missing-outcome bounds address separate questions.

The sample spans selected missions, phases and storm episodes. There are few severe events and the losses need not reflect the cost of a missed warning. Public test outcomes and retrospective products limit claims about prospective skill. The evaluation software does not audit arbitrary training programs.

The [event extensions](../README.md#separately-scored-event-extensions) cover next-day proton onsets after a quiet period and arrival times for confirmed shocks. These have separate denominators and metrics. The [historical release](../reproduce/README.md#original-v110-release) also has distinct rosters. Report the exact code and data version in any comparison.

## Access and maintenance

Public templates, checksums, code, project forecasts and aggregate outputs are versioned on GitHub. Download the measurements from their providers using the supplied programs. Keep local caches, test labels and derived training arrays off public uploads. Code is MIT licensed. See [source-specific terms](../SOURCES.md), particularly Kyoto's conditions for Dst. [For two partial-year files](../reproduce/VERIFY.md#if-an-annual-file-grows) we request only the frozen byte range. If a provider revises an input within the selected range, the check stops. Preserve the failing file identifier, report it via the [reproduction form](../.github/ISSUE_TEMPLATE/reproduction.md) without data or credentials, and use a matching archived version where permitted. Extending a schedule or changing a source requires a separate version.
