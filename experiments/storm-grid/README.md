# D2 storm hours with incomplete input histories

Would a comparison on the complete rows miss the hardest hours? In 2023–24 it drops eight of 15 grid targets at or below −200 nT. The [hourly study](https://github.com/ZubinZhou/SpaceWx-Bench/tree/436b4568f1069d45f8ac0d380c41b9cb27077f56/companions/time-transfer/storm-grid) adds all storm hours in the two image folds. This is a separate diagnostic, outside the 75-table replay.

| Dst ≤ −100 nT at +24 h | Issues | Storms | Scalar | Old images | Recent images | Recent − scalar (95% interval) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Complete inputs on grid | 58 | 16 | 131.92 | 133.37 | 132.50 | +0.58 [−5.61, +7.96] |
| Recovered grid issues | 11 | 2 | 256.18 | 246.03 | 244.80 | −11.38 |
| Full three-hour grid | 69 | 17 | 158.40 | 156.85 | 155.92 | −2.49 [−7.64, +6.24] |
| Grid excluding the May 2024 storm | 55 | 16 | 135.97 | 137.56 | 136.78 | +0.82 [−5.30, +8.09] |
| Every strong hour | 210 | 18 | 161.48 | 158.78 | 159.02 | −2.46 [−7.35, +6.21] |
| First minimum of each storm | 18 | 18 | 173.29 | 171.60 | 170.17 | −3.12 [−6.98, +2.06] |

Values are pooled RMSE or paired RMSE differences in nT, using training means at missing lags. The apparent lead changes with the roster. The intervals span zero. Whole storms are resampled together. Rows overlap. The 11 recovered cases support no separate inference. Selection by the outcome means this cannot establish general skill or detection performance.

## Reproduce with CPU and public sources

Use the [locked Python 3.11 environment](../../reproduce/VERIFY.md#1-install-one-cpu-environment-and-run). From the repository root, build only D2 and then run

```sh
python -B reproduce/run_calendar.py replay --dataset D2 --example --run .replay/d2
python -B experiments/storm-grid/replay.py --run .replay/d2 --out .replay/storm
```

If the full paper replay is already present, skip the first command and pass `--run .replay/audit`. The second command checks 17 files from a fixed materials ZIP. For an offline run use `--study DIR` pointing to the storm-grid folder of the materials branch, or `--archive FILE` with the [exact ZIP](https://codeload.github.com/ZubinZhou/SpaceWx-Bench/zip/436b4568f1069d45f8ac0d380c41b9cb27077f56). Use a fresh output path each time.

* [score.py](score.py) checks timing, coverage and training disjointness, then rebuilds 56 comparisons, 348 event rows and 696 leave-one-out rows. See `scores/summary.csv`.
* [check.py](check.py) independently reads four yearly OMNI2 files, reconstructs events and checks the groups, forecasts' alignment, weighted estimates and 10,000 bootstrap draws per panel. Its MSE decomposition is post hoc. See `verification.json`.
* [test_storm.py](test_storm.py) contains nine offline tests. Run `python -B experiments/storm-grid/test_storm.py`.
* No GPU is required to rescore the forecasts. Labels, per-event details and source images stay local.

## Refit the scalar model

Use `--refit` to fit on 862 and 1,178 matched rows in the two public D2 folds. This reuses all observations available to the original model, including exactly the same training times and lags. The calendar features end two hours before issue. Each history contains 24 observations per variable. No hourly test targets enter the refit.

The original scalar Ridge fit uses float32. The tested x86-64 hosts support AVX2 and FMA. On such hosts we reproduced the original settings with the Haswell OpenBLAS kernel, a two-thread limit and the locked NumPy/SciPy wheels. Use the kernel only on compatible hardware. For example on Linux

```sh
OPENBLAS_CORETYPE=Haswell python -B experiments/storm-grid/replay.py --run .replay/d2 --out .replay/refit --refit
```

On Windows PowerShell set `$env:OPENBLAS_CORETYPE='Haswell'` for the process first. The native SkylakeX kernel differed from the reference by up to 0.00524 nT and failed the 0.001 nT cross-platform refit test. Both reference-kernel checks reproduced the scalar predictions exactly. Rescoring the supplied predictions requires no BLAS setting. A separate [batch-size check](https://github.com/ZubinZhou/SpaceWx-Bench/blob/436b4568f1069d45f8ac0d380c41b9cb27077f56/companions/time-transfer/storm-grid/numerical-replay.md) concerns the original forecasts.

## Optional image extraction and refit

The initial online replay saves the 17 inputs in `.replay/storm/study`. Use your local study folder instead if you supplied `--study`. Inspect the native archive without downloading images

```sh
python -B experiments/storm-grid/images.py --study .replay/storm/study
python -B experiments/storm-grid/images.py --study .replay/storm/study --probe .replay/image-headers.json
```

The probe requests one byte per object, checking the version and size. Full encoding needs the [separate Surya environment](../surya/README.md), a BF16-capable GPU, space for 114.3 GB of raw frames plus the weights and cache, and sufficient host and shared memory. In that GPU environment, replacing the device index as needed, run

```sh
python -B experiments/storm-grid/images.py --study .replay/storm/study --encode .replay/encoder --gpu 0
```

Then return to the Python 3.11 CPU environment and use the same numerical settings with `--features .replay/encoder/features` instead of `--refit`. [refit.py](refit.py) checks all 107 vector hashes, fits 16 principal components per year on unique training pairs, and fits one Ridge head with equal half-weights on old and recent views of every training case. It compares 1,260 predictions including the scalar baseline. Exact feature hashes can be hardware sensitive. The two-platform tests reused locally verified frozen vectors. Only four new qualified pairs were encoded for this extension.

Credit NASA/IBM Surya, NASA/SDO and the AIA and HMI science teams, NASA SPDF and the OMNI contributors, WDC for Geomagnetism, Kyoto and the contributing observatories. Consult [source versions and conditions](../../SOURCES.md). The scientific archive can postdate the issue, even when observation support ends before it.
