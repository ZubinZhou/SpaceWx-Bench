# Reproduce the forecast update comparisons

[ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/value/SpaceWx-Bench-Value.zip) · [Expected results and verification](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/value)

Verify SHA-256 before extracting. The ZIP digest is `3b5a2bc66d709c9b519993dedd07a100d5c6b78c7e622642e825031eedcd9d58`. Extract into a short path. Use CPython 3.11 on Windows or Linux x86-64. With NumPy 2.2.6 and threadpoolctl 3.6.0 already installed, skip the first command. Package installation needs a wheel source. All scoring steps work offline. Allow time for the repeated resampling passes, which can take many minutes on a CPU.

~~~sh
python -m pip install --only-binary :all: --require-hashes --no-deps -r requirements.txt
python -B reproduce/check_value.py run
~~~

The runner requires a new directory. It checks the four pinned ZIPs before use and produces `run/verified.json` only after all stages pass. If any stage fails, keep its outputs and logs. A missing final receipt means incomplete verification.

| Study | Computation | Inspect in the run directory |
|---|---|---|
| D4 and D5 | Check the 513-file manifest and 14 submission interfaces including malformed rows | `submission/report.json` |
| File inspection | Recreate hidden-record comparisons, 60 panels and recovery budgets | `results/inspection/replay.json` |
| D6 | Rebuild source joins, fixed and learned services, dated submission, paired scores and sensitivity to time conventions | `results/radio/results/replay.json` |
| Delivery delays | Rebuild 9,583 decision menus. Recompute the sharp curves, independent routes and 54 radio control contrasts per block length | `results/arrival/` |
| D2 | Check all 39 reference files derived from public statistics. Run two policies including a separate implementation | `cold/cold.json`, `results/refresh/results/` and `voting/` |
| Paper | Regenerate five LaTeX tables and trace the selected CSV rows | `paper/` |

**Scope.** D2 simulation clocks do not establish real-time availability. The data providers retain their rights. Read the credits for each task. Entry with your own predictor on actual OMNI2 inputs requires the [locked historical editions](../experiments/refresh/raw.md). If unavailable, do not substitute a new release. The policy exercise and all comparisons in this kit remain executable. The [separate deadlines workflow](PORTABLE.md) can rebuild 108 archived tables with the full scientific environment. The [earlier calendars](UPDATES.md) use additional provider files. The four archives in this kit contain the same files as their standalone versions.

## Check the published prose

Run these commands from the repository root with the full companion branch next to it. Point `paper` at the extracted LaTeX directory. For the exact manuscript, the added check verifies 56 text fragments in 13 source lines. It checks contrasts whose signs have been reversed for presentation, confidence endpoints, percentage scales, comparisons with zero and leave-one-year-out sensitivity. It also checks the eight minute-end delay comparisons and both five-minute grace counts. A changed source layout can break its line references. These are targeted tests.

~~~sh
python -IBS reproduce/value_audit.py ../full-materials/companions paper statements.json
python -IBS reproduce/verify_claims.py ../full-materials/companions paper statements.json claims.json
~~~

## Test a D2 model without the 2026 file

For a smaller independent forecast test, place only the original `omni2_2023.dat`, `omni2_2024.dat` and `omni2_2025.dat` from [the locked inventory](../experiments/refresh/years.json) in a local cache. Source edition checks are mandatory. With the same Python 3.11 packages used for the offline study, from the main repository root run

~~~sh
python -IB reproduce/enter_history.py cache tested
~~~

The program uses the [fixed rule](enter_refresh.py) and all 13 views, with no training examples. The first December supplies history. It writes all forecast files before independently checking the keys, inputs, event labels and scores. [Expected](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/value/verification/replay/history.json) for 2024 and 2025 together is 75,400 forecasts and 624 scores, with matching submission and score digests across both entry paths. This is a subset test. It neither covers 2026 nor replaces the annual training API for a learned model. Use the [full implementation test](README.md#test-an-independent-d2-implementation) to include those histories.

## Reissue D2 from observations

The raw path needs [all locked inputs and all seven weight packs](../experiments/refresh/raw.md) and the pinned scientific environment. An audit of the Windows parameter replay exposed a rounding issue in the original raw workflow. For equal-weight donor mixtures, its independent verifier multiplied before summing. The scorer sums before dividing. A loss difference near the frozen active-block cutoff can change an integer count (158 versus 160). Use a separate directory for the corrected verification order. The original scorer, protocol, tolerances, reports and distributed kit stay unchanged.

From the repository root, after verifying the cache and models, run these commands. The second replaces the weight replay command in the original guide. Direct the last command at a checkout of the companion branch. Use a new destination each time. Keep raw inputs private.

~~~sh
python -B reproduce/prepare_refresh.py experiments/refresh private-study
python -B private-study/refresh/research.py reissued --cache cache --weights models --audit
python -B reproduce/value_stability.py experiments/refresh ../full-materials/companions/refresh/results reissued stability.json
~~~

For a local run completed through all 22 stages with the original verifier, including one that stopped on the block-count discrepancy, keep the study and its generated tables intact. After checking the inputs and weight hashes, run the following command. It checks the logs, repeats the summary in a fresh directory with the same adjustment as above, checks all 39 output file digests against the first attempt if present, and runs the frozen parameter tolerances.

~~~sh
python -B reproduce/recheck_refresh.py experiments/refresh reissued recheck
~~~

Require `recheck/verified.json`. To compare the initial tables with the release, use the same `value_stability.py` command. It reports numerical shifts, changes in probability-order counts and intervals that appear only after reissue. The study's original blank intervals stay blank in the benchmark. A reported zero-width interval after machine-scale drift provides no evidence of improved skill. A new training run has separate requirements and is outside this parameter comparison.

## Rebuild the kit and visual evidence

From the full main checkout set the first argument to the companions directory from the companion branch. Use LF line endings. This only reads the existing releases. To run from the main checkout without creating the outer archive, use the second command.

~~~sh
python -IBS reproduce/package_value.py ../full-materials/companions fresh.zip
python -B reproduce/check_value.py run --companions ../full-materials/companions
~~~

For the source audit, use the full companions tree, including the earlier update tables. Point `paper` at the extracted Overleaf directory containing `main.tex`. The audit checks 95 fields against stated display values and the byte contents and inclusion of five regenerated tables. It checks numerical statements, leaving interpretation to the reader.

~~~sh
python -IBS reproduce/value_audit.py ../full-materials/companions paper audit.json
~~~

To regenerate the figures, install Matplotlib 3.9.4 separately. Font files, compression and renderer versions can affect PDF bytes. Check the numeric traces as well.

~~~sh
python -B reproduce/value_tables.py ../full-materials/companions charts
python -B reproduce/value_clock.py experiments example
~~~

The supplemental tables for the earlier studies use [their own generation and checking procedure](UPDATES.md). The combined service and the same-file study use different fallback rules. Absolute MAEs among eligible pairs can differ from the corresponding scheduled averages. The arrival control tables mark issued-pair MAE and scheduled changes explicitly.
