# Recheck the complementary experiments

Use the [same Python 3.11 environment](VERIFY.md) as the 75-table paper replay. The additional runner first rechecks all 75 results and their evidence. It runs the local source code and verifies 42 selected files from [one pinned materials revision](https://github.com/ZubinZhou/SpaceWx-Bench/tree/8af33a2dde444eee6443316b41aa33b8e7cecd02/companions). It will never run code from that download.

### Linux x86-64

```sh
uv --no-cache pip install --python "$PY311" --require-hashes --no-deps --only-binary :all: -r reproduce/wheels/studies.lock
"$PY311" -B reproduce/replay_studies.py --run .replay/audit --cache .replay/study-inputs --out .replay/studies
```

### Windows x64 (PowerShell)

```powershell
& $py311 -m pip install --require-hashes --no-deps --only-binary :all: -r reproduce/wheels/studies.lock
& $py311 -B reproduce/replay_studies.py --run .replay/audit --cache .replay/study-inputs --out .replay/studies
```

Write to a new `--out` each time. The optional package is cdflib 1.3.6, needed only for `instruments`. Use `--only scores` to start small. Repeat `--only` to select multiple sections. With no filter, all four run.

| Section | What is computed | What to inspect under the output directory |
|---|---|---|
| `scores` | [Ap](../experiments/ap/README.md) availability, equal-count masks, product sensitivity, four [image-age panels](https://github.com/ZubinZhou/SpaceWx-Bench/tree/8af33a2dde444eee6443316b41aa33b8e7cecd02/companions/surya-image-age) and the [storm grid](../experiments/storm-grid/README.md) | `ap-coverage.json`, `ap-products.json`, `image-age.json` and `storms/scores/summary.csv`. Fixed errors, block totals or forecasts. No image training. |
| `decisions` | [Which measurement to recover](../experiments/review-intervals/README.md) across the three datasets. Select before reveal, verify by substitution and integer arithmetic | `decisions/summary.csv`, `by-phase.csv`, `natural.csv` and [two control tables](../experiments/review-intervals/controls/README.md) in `controls/`. Outages overlap. A simulated reveal is distinct from recovering actual data. |
| `instruments` | [PSP parent archive](../experiments/time-transfer/parent-archive/README.md), [Solar Orbiter stop and timestamp census](../experiments/review-intervals/support/README.md) | `spc/report.json`, `halt.json` and `timestamps.json`. Reproducing the specified stop is a successful check. It yields no label or support estimate. |
| `magnet` | [MagNet V1](../experiments/magnet/README.md) train, predict, score and independently recompute the pooled gaps. Both the primary result and exclusion of block 33 are checked. | `magnet/scores.json` and `magnet/verification.json`. All counts and block settings are exact. RMSEs, gaps and interval limits must agree within $10^{-7}$ nT. |

`studies.json` is created only on success. Check `sections` before quoting the result. It records the base receipt hash, elapsed time and result digests. The `magnet` run recreates the panel and rebinds newly produced files to local hashes. NPZ compression and creation times can differ. The code checks the one documented [link change](../experiments/magnet/README.md) in the protocol. `--only magnet` can run without `--run` and then does not verify the 75 base tables.

### Downloads and offline use

* In addition to the companion ZIP, `instruments` needs 79 NASA PSP CDFs and 49 Solar Orbiter CDFs (400,525,525 bytes combined). `magnet` needs two original ZIPs (399,617,607 bytes combined). Both [MagNet archives](https://zenodo.org/records/8197443) are public, including the file named `private.zip`. Range downloads resume from completed chunks. If range requests are unavailable, place the two original ZIPs under `.replay/study-inputs/magnet/`. A changed digest stops the run.
* For a repeat, use `--offline` with the same `--cache` and a fresh output directory. Keep the complete paper run and its `inputs`. If the base replay used a separate input cache or reference tables, specify `--inputs PATH` and `--expected PATH`. No instrument or MagNet files are needed for `scores` or `decisions`. The latter uses only the completed paper run.
* To check handling of bad downloads without a network, run `python -B reproduce/check_public_materials.py` and `python -B reproduce/check_studies.py` in the same environment. See [source terms](../SOURCES.md). Keep input files, labels and intermediate arrays local.
* The [event extensions and additional horizons](../reproduce/README.md), feature extraction and the original exact-refit environment remain separate. This runner checks the registered comparisons. It cannot establish historical receipt of data or independent adoption.
