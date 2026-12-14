# D2 from the original observations

[Fast offline study](paired/README.md) · [Design record](coverage-check.md) · [Source clocks and attribution](../experiments/refresh/sources.md) · [Refit receipts](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/retrain)

Choose the route that answers your question. No route reconstructs real-time Dst. The locked hourly edition contains retrospective processing. A simulated lag defines an information exercise on this archive.

| Question | What is required |
| --- | --- |
| Recompute conditional scores, their uncertainty and the four services | [Paired archive](paired/README.md). No original observations, account or GPU. |
| Check that the published receipts agree with the source versions, calendar and reported tolerances | Source checkout and the matching full-materials tree. Standard Python only. |
| Refit the two 48 to 24 hour tree arms for every D2 outcome | The 63 locked OMNI2 files from 1963 through 2025. The 2026 extension adds one historical prefix. |
| Check the new fit against the original parameters prediction by prediction | Also run the [full parameter replay](../experiments/refresh/raw.md) with its additional weights and inputs. |
| Retrain other views, other learners or models using artificial masks | Use the [original full experiment](../experiments/refresh/raw.md). The focal check does not cover those fits. |

## Verify receipts without fitting

Run at the root of the main source checkout. Here `../full/companions` is the companions directory from the matching full-materials revision. Preserve the original file bytes when checking out both branches. For a new checkout on systems that translate newline characters, use `git -c core.autocrlf=false clone`.

```sh
python -IBS reproduce/check_refit.py ../full/companions
python -IBS reproduce/check_complete_years.py ../full/companions
```

This checks the two source manifests, hashes of the scripts, the identities of all 64 accepted inputs, calendar metadata, all 52 per-year receipt hashes reconstructed from the prediction identifiers, and consistency of the comparison summaries. Hashes do not authenticate a download or substitute for an independent fit.

The second checker reconstructs 51 annual seals in both [runs](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/retrain/through-2025). A separate host fit all complete years in an input directory containing only the 63 required files. Every annual prediction hash matches the longer run.

## Refit from a pinned cache

Use a private directory outside the repository for original observations and model output. The following examples assume a new CPython 3.11 environment on Linux or Windows x86-64. Use the public [terms of use and input notes](../experiments/refresh/sources.md). The source checker and refit commands default to the 51 complete evaluation years **without opening a 2026 observation file**. This needs history beginning in 1963. A small suite first checks the clock, data gaps, event definitions and withholding of later inputs.

```sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r experiments/increment/refit.txt
python -IB reproduce/test_refit.py
python -IBS reproduce/refit_sources.py ../omni ../access.json
python -IB reproduce/refit_coverage.py fit ../omni ../trees
python -IB reproduce/refit_coverage.py score ../omni ../trees --receipt ../recheck.json
```

Use a new path for every output. If files are missing, the source checker records all failures and exits with status 2. To opt in to an HTTPS request for each missing year, use `--fetch` on the source command with a fresh receipt. A local file of the wrong version is never replaced. The full-year input names are `omni2_YYYY.dat`. Verify against [years.json](../experiments/refresh/years.json). The input manifest in the checkout also records the identity of the optional 2026 prefix.

For the 52-fold run in the paper, append `--last 2026` to **each** of the three commands starting at `refit_sources.py`. This adds `omni2_2026_Jan-Sep.dat`, exactly 6,552 hourly records. The [historical version descriptor](../experiments/continuity/version.json) specifies a Last-Modified time of 25 November 2026 19:08:39 UTC. The reader makes a conditional request and limits the payload to 2,149,056 bytes. Later versions and changes to their prefixes are inadmissible. If the version is no longer available, preserve the error, keep the original results unchanged and report which other route succeeded. A TLS failure is a transport error. Never disable certificate verification.

We checked the prefix first with the unchanged continuity reader. For that optional isolated probe copy `reproduce/check_edition.py`, `experiments/continuity/cache.py` and `experiments/continuity/version.json` into a new private directory, then run `python -IBS check_edition.py probe` from that directory. Check the status in `probe/edition.json`. Only `locked_prefix_verified` indicates success. The checked prefix then entered the 64-file audit as a cached file. The remaining years were obtained from the provider in that audit. These receipts document one successful test at one time. There is no promise of future availability. Where permitted, keep an access-controlled, read-only copy of the pinned inputs alongside hashes, acquisition evidence and provider terms. The release excludes the observations.

## What is recomputed

The new reader constructs hourly arrays, annual fit and test keys, all five channels and both model views. The old history starts 73 hours before a target and its last bin starts 50 hours before the target. The new history begins 49 hours before the target with its final bin starting at minus 26 hours. The last simulated measurement release is at minus 24 hours. The clock records and the digests of the feature arrays and training labels must match the original run. Every training verification has to be released strictly before 00 UTC on 5 December of the preceding year. Only the separate scoring command reads held scores and computes target-year outcomes.

Use one CPU thread with NumPy 2.2.6 and scikit-learn 1.7.2. Fit a separate histogram gradient boosting model for each stream, outcome and year. The two point targets are Dst and Kp. The event outcomes are entry and occupancy. The two commands separate prediction from evaluation. Completed years can be reused with `--resume` on an unsealed fit with identical code and settings. An interrupted partial year requires a fresh output folder. The final seal binds the inputs, fits and prediction identities. This protects against accidental changes. It is not a security boundary.

The scorer compares counts and summed squared errors with the eight original missingness states and regenerates three time and coverage arrays. Require identical counts. The absolute tolerances are 1e-6 for sums of point squared errors and 1e-8 for event sums. Distinguish these units from a per-case error. Preserve a receipt even if the tolerance check fails. The original public tables remain the scoring reference.

To additionally compare the new predictions with the output of a separate run of `experiments/refresh/research.py` using archived parameters, pass the latter run's output directory as the second argument.

```sh
python -IB reproduce/compare_refit.py ../trees ../reissued ../forecasts.json
```

This checks prediction files, parameter identities, target counts and dates before comparing the four forecasts in each arm. The point comparison is against a **fresh application of the original parameters**. Floating point discrepancies and errors above the 1e-8 tolerance are recorded separately. This exercise is limited to the specified tree arms and does not independently replicate the scientific sample.
