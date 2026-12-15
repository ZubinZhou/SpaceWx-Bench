# SpaceWx-Bench · Six tasks at fixed deadlines

**How much of a forecast update is useful?** Start with the manuscript and editable source at the outermost level of **SpaceWx-Bench-Six.zip**. Everything needed for the offline audit is in this one download. Earlier paper files inside the two study modules are historical dependencies.

[Paper and one download](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/fractions/paper) · [Version guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/six/README.md) · [Claims and limits](EVIDENCE.md) · [Data terms](SOURCES.md)

## Start here

1. Compare the outer file's SHA-256 with the version guide before running code. Extract to a short, writable directory. Keep both inner archives intact. Use **CPython 3.11**. The checked reference is 3.11.14 on Windows and Linux x86-64.
2. In that directory run the first command below. No Internet, GPU, third-party package or original data download is needed. Use a fresh output directory each time.
3. A successful run writes `out/complete.json`. Inspect `out/trace.json`, `out/article.json` and the nine regenerated exhibits in `out/tables/`. A missing or altered input stops the run. A checksum proves consistency with the hashed publication. It cannot establish historical receipt or prior knowledge.

~~~sh
python -IBS check.py out
~~~

The audit checks the paired study releases, joins 2,032 scheduled issue keys across editions, reconstructs grouped physical scores, exercises a new entrant, verifies exact label intervals and rebuilds the paper exhibits. The earlier checker also reconstructs the fixed and frozen D6 decisions and verifies integer proofs. Uncertainty is read from the locked records in this mode.

## Recompute the public results

Use an empty CPython 3.11 environment with the pinned x86-64 wheels. The installation step requires a package index or predownloaded wheels. Replay itself is offline. On systems with strict path limits use a short output name near the root of a writable volume.

~~~sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python -IB check.py rerun --mode replay
~~~

Look for `rerun/complete.json`. Machine details are separate in `environment.json`. The earlier numerical results are in `rerun/earlier/`. The additional results are in `rerun/four/replay/`. That replay recomputes 102 bulletin positions and reconstructs 72 physical estimates using 429 grouped records. It uses the stored simulated-panel draw maxima when combining the families. Its 34 output tables include task-specific portions of mixed files. Full 49-table reconstruction with the original restricted inputs is documented [separately](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/REPLAY.md). The earlier D2 and D6 checks have different input requirements. An optional D6 regression refit is documented in the earlier module. The public path does not retrain all models.

## Try a new pair of forecasts

After the standard-library run, the directory `out/study/experiments/fractions` contains a standalone example. From the extracted package root run

~~~sh
python -IBS out/study/experiments/fractions/certificate.py seal out/study/experiments/fractions/example/pair.csv mine.json
python -IBS out/study/experiments/fractions/certificate.py verify out/study/experiments/fractions/example/pair.csv mine.json out/study/experiments/fractions/example/limits.csv score.json
~~~

In `score.json` the exact fractions strictly beating the old and new forecasts are between 2/9 and 7/9. Replace `pair.csv` with your case, target, deadline, ready times, two predictions and a positive weight. Seal it before opening the verification file. Retain fallback predictions for all missed cases. When the target repeats, use the same target identifier and time. The [format and proof](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/CERTIFICATE.md) describe missing values, unbounded absolute loss and contradictory directions. Use new receipt and output names. The [model protocol](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4d6c9cccfb4d0c64b689b5746e50e3e41fffa76a/reproduce/submission/README.md#try-the-participant-interface) covers an independent D6 entrant.

## Follow an archive discrepancy

Open `out/trace.json` and follow the 31 May 2025 records. The 12:31 IEM stamp permits the copy predicting 10/3 for Kp at the start of 2 June. Two objects under the same slot predict 23/3 and have later timestamps. Neither qualifies at 12:35. To try another deadline use the forecast-only [SQLite tutorial](https://github.com/ZubinZhou/SpaceWx-Bench/tree/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/vintages). The evening flare comparison uses a different clock and a different set of products.

## File and study boundaries

- `out/prior/` and `out/study/` contain unmodified earlier and additional studies. Use the [pinned earlier edition](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4edda84f394ad9eabc66e0a3a1aa0be8c4f558e0/reproduce/submission/RELEASE-20261215.md) and [additional source tree](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/README.md) to inspect decisions made during development.
- `out/display-rows.json` maps generated exhibits to public rows and exact intervals. `out/rejections.json` lists 42 rejected changes in this integration. These tests cover selected claims. Interpretation still requires reading the studies.
- The author placeholder must be replaced by the confirmed authors and affiliations before submission. This archive records a research draft. It makes no claim of acceptance, live delivery, prospective testing or external validation.
- Code is MIT licensed. Retain the [attributions](docs/UPDATE-SOURCES.md) and provider terms when using data or forecasts. Use official sources for operational warnings.
