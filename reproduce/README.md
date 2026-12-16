# Reproduce SpaceWx-Bench

**When Do Forecast Updates Help?** · [Paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/alerts/SpaceWx-Bench-KDD-2027-preview.pdf) · [Reproduce](../experiments/alerts/README.md) · [Six tasks](../experiments/decisions/START.md) · [Try a model](../experiments/decisions/README.md)

Would a second observation help? Which predictions fail together when one bulletin goes missing? Do extra detections survive the same false alarm budget? SpaceWx-Bench retains the predictions due, available input versions and backups so these changes can be scored on the same targets.

[Compare two storm definitions and shared outages](../experiments/decisions/RESULTS.md) · [Equal false positive rates and spacecraft coverage](../experiments/alerts/METHODS.md) · [Checks](../experiments/alerts/platforms.json)

## Previous release and numerical archives

**Does the more accurate service gain more from a wind update?** [Compare seven services](../experiments/models/README.md) · [Offline analysis](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/models/SpaceWx-Bench-Models.zip) · [Previous review edition](https://github.com/ZubinZhou/SpaceWx-Bench/tree/8597e1b4e1c785131a9b874c7a04da813c2c1fcf/reproduce/records/access/edition)

**D2 tutorial.** [Run the example, score a new model or reconstruct the tables](../experiments/access/README.md) · [Offline study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e96093190d9f6a90f626e4c2c67ab61d6630cc07/companions/access/SpaceWx-Bench-Access.zip) · [Previous paper](records/priorities/README.md)

[31-page article and checks](records/models/README.md) · [Earlier combined study](records/paper/README.md) · [Downloads and recovery](records/paper/RELEASE-RECORDS-20261216.md) · [29 KB example](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-Example.zip) · [Combined study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-KDD.zip) · [Earlier figure numbering](records/paper/EVIDENCE.md)

**Run the prior article.** Extract [the article kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/models/SpaceWx-Bench-Review.zip). See the [commands and three numerical packages](records/models/README.md), [reference receipts](records/models/verified.json) and [preceding article](records/review/README.md).

**Change one assumption.** [Score a new CSV](records/access/SCORING.md) · [Test other lead weights](records/horizon/SCORING.md) · [Remove a report key](records/access/join/README.md) · [See negative results](records/horizon/RESULTS.md)

**Want one result?** From the repository root run `python -IBS reproduce/records/paper/try_archive.py` with CPython 3.11. No network or third-party packages are required. With `--plan-only` the program locates a forecast worth keeping without reading the outcome.

**Does the answer change at 45 h?** The [follow-up by lead](records/leads/README.md) checks five solar panels at six rates. The [6.2 MB download](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/leads/SpaceWx-Bench-Lead-Audit.zip) includes its fixed input. Extract once and run `python -IBS check.py` there. [See all lead decisions](records/leads/GRID.md) or [check the GB backup assumption](records/leads/SCORER.md#which-electricity-service-has-a-backup). The current article covers this follow-up. The numerical releases stay separate.

**Reproduce the original study.** Extract the combined kit and run `python -IBS check.py demo --mode quick` there. See [all three modes](records/paper/BUNDLE.md) and [reference receipts](records/paper/cold-start.json) before running the complete studies. Checks from retained evidence and refits have separate coverage. The [6.14 MB study](records/README.md) works without the six-task archive.

**Want to use your model?** Use [ordered histories](../experiments/records/TOOL.md) for fixed alternatives, the [D6 submission protocol](../experiments/transfer/ADAPTER.md) for the five solar panels, or [other task scorers](UPDATES.md#enter-a-new-forecast). Check the [data conditions](../experiments/records/RIGHTS.md).

**Before requesting a worst case.** The ordered-forecast scorer can replay specified missing IDs even when sources interleave. With up to 14 exposed reports it can enumerate the worst set. Above 14 it needs NumPy and each nonzero interaction must span consecutive releases in time order. The limit concerns the whole exposed roster, even if the budget is two. [Check your case](records/leads/SCORER.md)

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link, including in adaptations, and require the same attribution and onward requirement in further sublicences. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalog](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Preserve source notices in both components.

## Earlier six-task edition with alternative histories

[Previous article](transfer/history/README.md) · [Offline ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip) · [Fixed inputs and receipts](transfer/history/RELEASE-HISTORY-20261216.md) · [Coverage and clocks](transfer/history/kit/CLOCKS.md) · [Add your own model](../experiments/transfer/ADAPTER.md)

Run `python -IBS check.py out` in the extracted complete ZIP with CPython 3.11. See the [audit and numerical replay guide](transfer/history/kit/README.md), [evidence map](transfer/history/kit/EVIDENCE.md) and [source terms](transfer/history/kit/SOURCES.md).

The revised article adds a [test of two history rules](transfer/history/kit/HISTORY.md) and incorporates the [decision-window replay](transfer/history/kit/ASOF.md). The [first transfer paper and recovery files](transfer/RELEASE-20261216.md) remain available.

## Preceding US and six-task edition

[US article](action/README.md) · [Complete offline ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/9eeba854b08271dbf042b1e19d13481dd623330c/companions/action/paper/SpaceWx-Bench-KDD.zip) · [Versions and checksums](action/RELEASE-20261215.md) · [Action study](../experiments/action/README.md) · [Bring predictions](../experiments/action/PARTICIPANT.md)

Start with the [two-file example](action/kit/README.md) or the [evidence map](action/kit/EVIDENCE.md). Run `python -IBS check.py out` from the complete download. Use the [preceding edition](audit/README.md) for its original ten-ranking test.

## Earlier studies and components

[Six-task paper and offline replay](six/README.md) · [Verified version](six/RELEASE-20261215.md) · [Single download](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/8a022d421c0153f71715e3594ba32b561c691f85/companions/fractions/paper/SpaceWx-Bench-Six.zip) · [Evidence by task](six/kit/EVIDENCE.md) · [External model example](submission/README.md#try-the-participant-interface)

Run `python -IBS check.py out` inside the extracted **Six** archive with CPython 3.11. This rebuilds eight tables and one figure and checks the older studies. For the earlier paper and its 93 policy comparisons use the [previous package](submission/RELEASE-20261215.md) and [earlier tests](submission/tests/README.md).

[Replay the four partial-update tests](../experiments/fractions/README.md) or [evaluate a forecast pair with the Python standard library](../experiments/fractions/CERTIFICATE.md).

## Component studies and historical versions

[Final direction controls](../experiments/direction/README.md) · [Download the Direction ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/joint/direction/SpaceWx-Bench-Direction.zip)

[Earlier Article package and proofs](final/README.md) · [Test your own forecasts](final/GUIDE.md) · [Download the Article ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/joint/paper/SpaceWx-Bench-Article.zip)

[Recover an archive without its Article ZIP](recovery/README.md) · [Edit the earlier manuscript](recovery/EDITING.md)

[Check simultaneous reversals](../experiments/joint/README.md), [assess your own comparisons](../experiments/joint/METHOD.md) or download the [Joint ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/joint/SpaceWx-Bench-Joint.zip).

[Check the earlier paired article](ARTICLE.md) or [use the paired evidence download](EVIDENCE.md) to trace the tables and test a model.

[Evaluate one decision at a time](radio_stream/README.md) to avoid passing a year of unlabelled test inputs to a new predictor.

For the two conditional studies start with the [offline review and entry guide](radio_entry/README.md). To verify the original versions or refit the two D2 tree arms follow the [observation guide](COVERAGE.md).

For forecast updates follow the [replay instructions](UPDATES.md) or [portable examples](PORTABLE.md). For the earlier paper follow the [complete CPU verification](VERIFY.md). To evaluate a new submission use the [fixed-calendar guide](CALENDAR.md). The combined replay builds D1, D2 and both D3 transfer directions. Use [selection analysis](../experiments/calendar-selection/README.md) to reproduce the loss accounting and [archived submissions](../experiments/archive-transfer/README.md) to compare denominators.

Start with the [offline study kit](VALUE.md) to reproduce the comparisons across D2 and dated products, then choose a specific model or policy entry point.

## Test an independent D2 implementation

For an entry test without any 2026 files, use the [three-file example](VALUE.md#test-a-d2-model-without-the-2026-file).

Use Python 3.11 with the [pinned environment](../experiments/refresh/requirements.txt). From the repository root, check the companion kit and run a second policy with one vote per task. No observations are needed for these two commands.

~~~sh
python -B reproduce/check_refresh.py SpaceWx-Bench-Refresh.zip cold ce58431057b99568e23f3cfc3680083178e959df9b1c5dbf38477e534a98fce6
python -IBS experiments/refresh/play.py votes --player reproduce/vote_refresh.py
~~~

To test [a separate forecast implementation](enter_refresh.py), first obtain the [original pinned files](../experiments/refresh/raw.md) for 2012 through the September 2026 prefix. Place these in a single cache directory. Then run

~~~sh
python -IB reproduce/enter_refresh.py cache tested
~~~

The entrant is a parameter-free integration test with no trained parameters or score optimization. We had seen the benchmark. It moves Dst halfway to the prior daily mean, uses a speed proxy for Kp with a default when speed is absent, predicts no entry, and carries forward daily occupancy. Both the forecast and policy examples use the public interface. The forecast test grades all 13 views in 2024, 2025 and January–September 2026, including 2,730 uses of the speed fallback. It independently reconstructs the forecasts, event labels, denominators and scores. These checks establish that a separate implementation can run. They measure neither third-party adoption nor the quality of this example as a scientific baseline.

## Additional tasks

Use the [D6 instructions](../experiments/radio/README.md) to submit forecasts and to repeat the 24 annual radio flux folds with each of two timing conventions. See the separate [inspection exercise](../experiments/inspection/README.md) to test a record ordering. Run the following commands from the repository root, using Python 3.11 and NumPy 2.2.6 for the radio flux study. Each archive can be rebuilt from this checkout.

~~~sh
python -B experiments/radio/replay.py --out radio-run
python -IBS experiments/inspection/replay.py --out inspection-run
python -IBS reproduce/package_radio.py --out SpaceWx-Bench-Radio.zip
python -IBS reproduce/package_inspection.py --out SpaceWx-Bench-Inspection.zip
~~~

## Original v1.1.0 release

The registered historical release covers Wind magnetic-field magnitude at +72 hours (D1), Kyoto Dst at +24 hours (D2), and local radial proton speed on two held-out spacecraft at +24 hours (D3). Run `python reproduce/fetch_release.py core` from the repository root to obtain the original ZIP. The [archive registry](../ARTIFACTS.json) lists the other downloadable studies and their checksums. This workflow also uses separately installed Python 3.9 and 3.11 interpreters and Internet access to PyPI and the public NASA data services.

## Reproduce from an empty directory

On 64-bit Windows, run the commands below from the repository root. Use executable paths for PY39 and PY311, the v1.1.0 ZIP path for KIT, and a previously unused output directory for WORK.

    PY39 -B reproduce/public_reproduce.py --kit KIT --work WORK --python39 PY39 --python311 PY311
    PY39 -B reproduce/collect.py --kit KIT --work WORK --out NEW_RECEIPTS

The first command checks the ZIP and extracts it. It installs the three sets of pinned requirements directly from PyPI in isolated environments with the pip cache disabled. It downloads 235 R2 files and the 16 cross-spacecraft inputs to fresh caches, then invokes the package's benchmark.py reproduce entry point on the verified public bytes. SKLearn fits the two R2 reference models in their registered environments. The D3 replay reconstructs the labels, AR and Ridge references and orbit groups. The remaining listed forecasts are scored from the supplied frozen outputs. WORK/replay/main.csv contains the 26 comparisons. A failure during fetching or installation leaves the stage logs in WORK. A new output directory gives a new acquisition attempt.

collect.py checks every downloaded file against the original package, inspects all three environments and verifies the result digests. It writes compact receipts without redistributing observational payloads. Python 3.9.2 and 3.11.14 on 64-bit Windows are the tested interpreters. The pinned packages and the original byte-level reference checks make platform and native-library differences relevant. The v1.1.0 package README documents the Windows cross-spacecraft handling of five last-decimal Ridge predictions.

## Verification files

- [acceptance.json](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/acceptance.json) gives the acquired input count, exact matches, total size and comparison checks.
- [source_receipts.json.gz](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/source_receipts.json.gz) gives each registered target, public URL, response digest, size and identity check. R2 includes tried responses. For JPL's generated replies the receipt also records the SHA-256 of the vector section between the SOE and EOE markers. The current response envelope can have a different hash.
- [environments.json](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/environments.json) records pinned and installed versions and interpreter versions.
- [wheel_receipts.json](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/wheels/wheel_receipts.json) records public PyPI release URLs and verified SHA-256 digests for the actual Windows wheel filenames identified in the installation logs. The preparation command uses the pinned requirements shipped in the v1.1.0 ZIP. To install the same Windows wheels with explicit pip hash enforcement in separately created environments, use the following commands with the appropriate interpreter.

      C1PY -m pip --isolated install --no-cache-dir --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r reproduce/wheels/requirements-c1-win64.lock
      C2PY -m pip --isolated install --no-cache-dir --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r reproduce/wheels/requirements-c2-win64.lock
      PLOTPY -m pip --isolated install --no-cache-dir --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r reproduce/wheels/requirements-plot-win64.lock

- [main.csv](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/main.csv), [checks.json](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/checks.json), [R2 verification](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/r2_verification.json) and [D3 verification](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/c5_verification.json) contain the rebuilt results and checks. The R2 component records cache use during its scoring stage. Its cache was populated directly from official public URLs earlier in the same empty-directory experiment.
- [wheel_locks.py](wheel_locks.py) can regenerate the three Windows lockfiles and verify the individual wheel downloads using the public PyPI release API and the installation logs in WORK.

      PY39 -B reproduce/wheel_locks.py --work WORK --out NEW_WHEEL_RECEIPTS

R2 evaluates the public D2 cohort of 8,055 issues. The full historical cohort also needs the original versions of the 2026 OMNI2 annual file and the GFZ consolidated series. A separate check of the listed URLs and official mirrors on 12 December 2026 returned different versions for both files. The 251 acquired inputs exclude those two out-of-scope files. The separate [forecast update study](UPDATES.md) pins a different OMNI2 edition for January–September 2026. It cannot replace the earlier edition. The historical release also includes 491 Wind issues, 443 eligible Solar Orbiter issues and 268 eligible PSP issues. A verifying radial wind speed is available for 381 and 224 issues, respectively. Each direction uses its own orbit-weighted score. [Two source checks](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/online/full_scope_probe.json) · [Probe script](probe_full_scope.py)

This companion covers the continuous tasks. The SEP and CME extensions have their own event protocols and public-source replay artifacts. The paper's use of model forecasts and the verified participant subsets is documented in the core release.
