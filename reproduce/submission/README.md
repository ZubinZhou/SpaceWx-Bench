# SpaceWx-Bench: The Value of Forecast Updates at a Fixed Deadline

[Version record](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/submission/RELEASE-20261215.md) · [Paper and download](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/joint/submission) · [Input code](https://github.com/ZubinZhou/SpaceWx-Bench/tree/5b34235b11630dcb6beaab9a8c287be0f2edd483) · [Input data](https://github.com/ZubinZhou/SpaceWx-Bench/tree/0e836d00ee1df7d15c437d80334746e1e075daba/companions)

Use **SpaceWx-Bench-Submission.zip** for the research edition of 15 December 2026. Compare its SHA-256 with the record before running any code. Extract once, to a short writable path. Run the commands below **inside the extracted directory**. Leave inner ZIP files closed. If reading this on GitHub, download the package before running `check.py`.

The PDF and editable source at the root are the current pair. An earlier package contains its own historical paper and tests. The underlying scientific data and published results are preserved. The current paper corrects the date label for the 692 D1 issues (1 January 2023 to 14 October 2026) and distinguishes the two 2023 decision blocks at 28 days from the single block at 56 days. Neither correction changes scores.

## Choose a check

Each command uses CPython 3.11, a CPU and an output directory that does not yet exist. Use a clean virtual environment for numerical runs. We tested Windows and Linux on x86-64. On Windows keep paths short, for instance `C:/swx`. No execution step calls a remote data source. Wheel installation can use your own cache with `--no-index --find-links WHEELS`.

**1. Audit the release using only the standard library.**

```sh
python -IBS check.py out
```

Open `out/complete.json` after success. In `out/evidence.json` each of 21 selected claim groups links paper passages to the underlying tables, counts or proof results. This is a set of specific checks on text and numbers. It cannot establish truth for the whole manuscript. `layout.json` records an independent build of the PDF, a six-author layout test and the source hashes. The audit checks that record without installing LaTeX.

The audit also checks prior reports and proofs, reconstructs 3,012 daily decisions and their issued inputs, verifies 18,072 absolute losses in quarter units, and rebuilds the policy tables and figure. It reads previously computed sampling intervals.

**2. Replay the data, model interfaces, comparisons and uncertainty calculations.**

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python -IB check.py rerun --mode replay
```

**3. Include the D6 regression fits on Linux.**

```sh
python -m pip install --only-binary=:all: --require-hashes -r refit.txt
python -IB check.py fit --mode refit
```

For the first two modes, compare `complete.json` with the cross-platform record. The machine-specific details are in `environment.json`. Numerical modes verify 147 earlier products in `core/portable.json` and feed four checked artifacts into the direction study. Two implementations recompute all 1,056 band records. `core/complete.json` can differ across machines because it identifies local model receipts. `rules/verified.json` lists the scientific outputs and 27 clock and corruption tests.

## Follow one example

Use the output of the second command. All paths in the table are relative to `rerun/`.

| Question | Where to look |
| --- | --- |
| What was available at 23 UTC on 1 January 2024? | In `core/paired/run/replay/base/scores/menu/` join `menu.csv` to `sources.csv` on the 2 January target, 21 h lead and decision. The observation is 136. Both `step` and `old1` are 4. The new and previous forecasts equal 140. |
| How can an unchanged number help a refitted regression? | See the worked example in Appendix B. The fixed substitution has zero effect on all 325 repeats for this lead in `core/paired/run/revisions/breakdown.csv`. The augmented model also changes the coefficients on other fields. |
| Did the two studies see the same report? | `lineage.json` checks this example and matches the common fields on all 3,012 test decisions. `lineage.py` compares clocks, dated source identifiers, lags, values and fallbacks. |
| Which rule used which feedback? | `rules/issued/policy.csv` records cutoffs, counts and weights. `rules/issued/initial.csv` has the three mappings per lead. Compare with `core/study/calibration/decisions.csv`. Only after prediction do we use the verifying values in `rules/scores/losses4.csv`. |
| How sensitive are the rankings? | Inspect `rules/scores/bands.csv` with `family=93`. Look up the exact timing problems in `core/study/joint.csv`, `core/study/marginal.csv` and `core/examples.json`. |
| How do I recover the typeset policy evidence? | Compare the six TeX files in `tables/` to the source ZIP. Three policy tables and `direction.tex` are generated, and two earlier tables get clearer labels. |

## Try the participant interface

Run the following from the same directory after the numerical replay. These commands exercise a separate midpoint worker with one test example per interaction. They use only the released observations, target dates and historical schedules.

```sh
python -IB rerun/core/paired/stream/stream.py rerun/core/paired/run/replay mine --history-only --model rerun/article/midpoint.py
python -IBS rerun/article/bridge.py mine rerun/core/joint/inputs.zip example --fixed
python -IBS rerun/core/joint/enter.py example/case.json reverse --verify rerun/article/proofs/history-reverse.json
python -IBS rerun/core/joint/enter.py example/case.json protect --verify rerun/article/proofs/history-protect.json
```

Expected minima for this worker are 164 delays to reverse all three signs and 457 on-time confirmations to protect all three. To change the model, read [the full entry guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/5b34235b11630dcb6beaab9a8c287be0f2edd483/reproduce/final/GUIDE.md) or `rerun/article/GUIDE.md`. In those examples the article scripts are under `rerun/article/` and the old `run/` prefix corresponds to `rerun/core/`. Run only trusted models. The interface is chronological and public. It does not sandbox code or hide public labels.

Use `--fixed` only for rules with fixed within-fold parameters, no test-time state, no receipt-time input and the declared common backup. The supplied proofs apply only to the supplied data and model. A different model needs its own verification. Do not use this shortcut to delay feedback to a learning policy.

## Interpretation and scope

* At 45 h, Split and Fixed reduce MAE against a globally fit blend by 0.517 and 0.535 sfu. Against Split, Fixed changes MAE by −0.018 and Frozen by +0.024 sfu. Both retain zero across four simultaneous 95% bands at every lead. There is no equivalence margin. In the 2026 portion, Split and Fixed trail Global at 69 h.
* The [direction design](https://github.com/ZubinZhou/SpaceWx-Bench/blob/5b34235b11630dcb6beaab9a8c287be0f2edd483/experiments/direction/DESIGN.md) records the post hoc origin of both controls. Final policy summaries use 93 comparisons. The 81 and 90 comparison families remain available for audit. Historical intervals condition on fitted predictions. They cannot undo selection after seeing a result.
* D1–D3 use simulated input delays. D4–D6 use dated publications and archive clocks. None establishes a receiver's time of receipt. Ten regression signs with fixed fits can reverse together with 230 delayed reports. This is a worst-case result under a specified delay cap, without a probability estimate.
* The package includes derived research data. The offline D2 analysis checks annual predictions or statistics, tables and earlier refit receipts. It does not fit all D2 models. [Coverage and raw refit requirements](https://github.com/ZubinZhou/SpaceWx-Bench/blob/5b34235b11630dcb6beaab9a8c287be0f2edd483/reproduce/COVERAGE.md) describe the exact observation editions. Reassembling a ZIP cannot recover historical raw data that a provider no longer offers.
* Retain [terms and attribution](SOURCES.md), [source-specific details](docs/UPDATE-SOURCES.md) and the [code license](LICENSE). Do not use these retrospective comparisons to issue warnings.

## Recover this package from two Git checkouts

The [paired release record](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/submission/RELEASE-20261215.md) names the exact commits and expected ZIP digest. With Git line-ending conversion disabled, use `python -IBS MAIN/reproduce/submission/rebuild.py FULL restored.zip SHA256`, replacing the capitalized arguments. `MAIN` and `FULL` are the corresponding checkout roots. This reads the paper, two older archives and 18 code or metadata files. It does not need the intact Submission ZIP. To recover the earlier Article package from separate evidence, see [its recovery procedure](https://github.com/ZubinZhou/SpaceWx-Bench/tree/5b34235b11630dcb6beaab9a8c287be0f2edd483/reproduce/recovery).
