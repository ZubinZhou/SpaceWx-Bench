# Access and reproduction

[Data card and maintenance](DATA_CARD.md) · [Machine-readable task records](dataset.jsonld) · [Paired checks](../experiments/validation/README.md)

[Quickstart, verified downloads and fallback paths](../experiments/value/README.md) · [Compared resources](../experiments/value/COMPARISON.md)

Run `python benchmark.py inputs --json` without network access. The optional `python benchmark.py fetch --tasks D2 --out private` retrieves pinned historical files into a fresh private directory, writes audit.csv and returns a nonzero status on incomplete access.

Start with a full checkout. For the environment see [setup](../START.md). Use a fresh output path for each run.

```sh
python benchmark.py catalog
python benchmark.py core --out example
python benchmark.py inputs --json
```

Catalog lists the development splits. Core replays stored predictions. Inputs inventories external editions without downloading them. D1 to D3 official scores require the pinned versions. D4 to D7 can use offline records. A forecast count includes repeated decisions or verification variants. Target counts here are sums within task folds, not independent observations. R1, R2 and R3 reuse D7, D5 and D6 records.

| Task | Sources | Access | Calls | Targets within folds | Conditions to check |
|---|---|---|---:|---:|---|
| D1 | Wind MFI and merged plasma | 219 files | 692 | 692 | Provider credit and edition pins |
| D2 | OMNI2 and Kyoto Dst | 16 annual files | 8760 | 8760 | NASA and upstream credits, Kyoto scientific use conditions |
| D3 | COHOWeb and JPL Horizons | 14 files and 2 trajectories with receipts | 1340 | 1340 | Mission and provider credits, vector table hashes |
| D4 | SWPC, GFZ and DGD | Offline after setup | 38720 | 4840 | Provider terms, GFZ CC BY 4.0 |
| D5 | SWPC and flare catalogs | Offline after setup | 4840 | 605 | SWPC and catalog-specific terms |
| D6 | SWPC radio reports | Offline after setup | 3012 | 1004 | SWPC source terms |
| D7 | Native probabilities, SWPC and GFZ | Offline after setup | 9664 | 4840 | Derived predictions and GFZ CC BY 4.0 |

[Machine-readable split and access data](access.json) · [Source notices](../SOURCES.md) · [Forecast updates](UPDATE-SOURCES.md) · [Scoring terms](../experiments/support/scoring/RIGHTS.md). These notices govern source use. The code license does not cover third-party data. Keep originals and individual predictions local.

## Reproduce the Dst coverage analysis

Start with the [coverage and substitution guide](../experiments/comparisons/external/README.md). Run python evidence.py from the checkout for the arithmetic check. Rebuilding the models also requires 16 annual OMNI2 files containing Dst, a verified SuryaBench release, and LightGBM. No GPU is needed. The commands below build calendars, not the model fits. Keep the working directory outside Git.

## Prepare a scalar task

```sh
python benchmark.py inputs --tasks D1 --d1 PATH --local-only --prepare new-local
python benchmark.py inputs --tasks D2 --prepare new-provider
```

The second example may contact providers. For D3 use --tasks D3 and optionally --d3 PATH with --local-only. On a checksum or receipt failure, recover the matching edition or stop. Never silently substitute a later release. Report edition problems with task, version and digest, omitting local paths. Pin the checkout commit and archive access.json with scores. Changed editions require a new manifest and separate scores.

## Rebuild the two full comparison studies

```sh
python benchmark.py study --out scores
python benchmark.py time --out resampled
```

Use Linux with g++ (C++17, or set CXX to an equivalent compiler) or an x64 MSVC shell. Linux loads ELF libraries with the existing .dll filenames. Both runners compare every generated reference table to its stored bytes. This checks scoring of archived forecasts, not model retraining. See the [paper guide](../paper/README.md) for figure inputs.
