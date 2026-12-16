# SpaceWx-Bench

**Does the update change your decision?** [Try a model](experiments/decisions/README.md) · [Six tasks and data access](experiments/decisions/START.md) · [What changes and what stays the same](experiments/decisions/RESULTS.md) · [Offline kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/decisions/SpaceWx-Bench-Decisions.zip) · [Platform checks](experiments/decisions/platforms.json)

In the historical Kp exercise, a fixed blend loses on all 12 complete schedules at 24 and 48 hours. A calibrated combination beats a matched classifier on the same schedules. At 72 hours the bulletin covers no targets. Run the example with Python 3.11 and change one function.

**Does the more accurate service gain more from a wind update?** [Compare seven services](experiments/models/README.md) · [Offline analysis](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/models/SpaceWx-Bench-Models.zip) · [Previous review edition](https://github.com/ZubinZhou/SpaceWx-Bench/tree/8597e1b4e1c785131a9b874c7a04da813c2c1fcf/reproduce/records/access/edition)

**When Do Forecast Updates Help?**

[Paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/records/models/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/models/SpaceWx-Bench-KDD-2027-Overleaf.zip) · **[Article kit, 3.48 MB](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/models/SpaceWx-Bench-Review.zip)** · [Replication guide](reproduce/records/models/README.md) · [Checks](reproduce/records/models/verified.json)

A daily report supplies three forecasts. Tomorrow, its measurement can also change a model input. **If one report goes missing, which users still benefit from updating?** SpaceWx-Bench links deadlines, inputs, predictions, backups and observations across [six space-weather tasks](#datasets). It also tests the method on British electricity demand.

## Quick start

From the root of a main checkout with CPython 3.11, run one real-data comparison. No account, packages, archive download or GPU.

~~~sh
python -IBS experiments/access/start.py
~~~

On **18,475** days, let the new wind update miss its deadline whenever the earlier ground record shows a disturbance. The forecast then falls back **2,710** times. The presence score costs **1.433** more per 1,000 targets than uniform loss with the same annual counts. Change the trigger with `--when bz`. These are simulations. We have no receipt log.

| Your goal | First step | What you need |
|---|---|---|
| Try the example without Git | [Offline D2 ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e96093190d9f6a90f626e4c2c67ab61d6630cc07/companions/access/SpaceWx-Bench-Access.zip) · [Results](experiments/access/RESULTS.md) | Extract it and run the same command |
| Change the user's lead weights | Open `Weights.html` from the article kit above | A browser, offline |
| Submit forecasts | [CSV adapter](reproduce/records/access/SCORING.md) · [Annual D2 contract](experiments/refresh/entry.md) | The application determines the required keys |
| Fit a network | [PyTorch tutorial](experiments/access/README.md) · [Source inventory](experiments/access/inventory.py) | Demo on synthetic data, pinned OMNI2 for real fitting |
| Audit the paper | [Guide](reproduce/records/models/README.md) · [Paper checks](reproduce/records/models/verified.json) · [D2 checks](experiments/access/platforms.json) | Archived differences suffice for the new tables |
| Find a task | [Six calendars](#datasets) · [All experiments](experiments/README.md) | Check the clock, fallback and coverage first |

## Models and calendars

| Question | Entry | Scope |
|---|---|---|
| Does a patch Transformer help at fixed inputs? | [Loader, network and scoring](experiments/access/patch.py) · [All scores](experiments/access/results/scores.csv) | D2 wind refresh, 2022–25. Better presence can coexist with contradictory event probabilities. |
| Is a different input worth buying? | [Tree, linear and channel attention](experiments/refresh/README.md) | 13 information sets, annual folds and natural gaps |
| Can I replace a scalar model? | [Torch adapter](experiments/access/scalar.py) · [Fold construction](examples/fit/README.md) | Earlier D1, D2 and two D3 directions, separate from the wind refresh |
| Where are the other AI baselines? | [GRU and zero-shot Chronos](benchmark/expected_table.json) · [Surya](experiments/surya/README.md) · [Storm control](experiments/storm-grid/README.md) | Legacy C1/C2/C5 correspond to D1/D2/D3. Chronos is D3 only. Pretraining overlap cannot be excluded. |

The tables use different calendars. Compare predictors only on the same task, scheduled dates and input permissions. [Earlier 29-page paper and checks](reproduce/records/priorities/README.md) remain available.


## One report, six uses

![Withholding the 5 January 2024 US bulletin loses 21 solar flux units of total relative advantage on its three predictions. If the report stays missing, three later trend decisions cost another 8.5 units.](reproduce/records/access/report.png)

The rule takes the solar radio forecast when its direction agrees with the recent trend and otherwise repeats the reading. Without the past reading it uses the midpoint. For the 6 January target, predicting 155 instead of 153 for an observed 159 saves two units of absolute error. If both services use the backup, that advantage disappears. The table adds changes in **relative** error over predictions. The same missing report can affect several deadlines.

## One archive, two users

Open `Weights.html` in the [article kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/models/SpaceWx-Bench-Review.zip). Try the US 2024–September 2026 archive with up to 98 of 981 complete reports missing. Each entry is the **smallest reduction in mean absolute error** over allowed sets of missing reports. Positive favors updating. The unit is sfu, a solar flux unit.

| Weights on 21, 45 and 69 hours | Back by the next decision | Missing permanently |
| --- | ---: | ---: |
| 1 ∶ 1 ∶ 1 | +0.166 | +0.078 |
| 3 ∶ 1 ∶ 1 | +0.074 | −0.027 |

Change the short weight from 3 to 2. Both guarantees now hold. [Compute the exact minima](reproduce/records/access/SCORING.md) or [inspect the dates and critical weights](reproduce/records/horizon/RESULTS.md). The illustration was chosen after scoring. Differences are small and depend on the period. Removing 2025 changes the conclusion. No receipt probabilities or operating costs are inferred.

**When are summaries enough?** For a fixed score, priority and budget, a published minimum answers the worst-case question. To change priorities, separate minima may refer to incompatible dates. Even keeping all equal-weight scores and every single-lead minimum can leave the answer open. [Three reports prove why](reproduce/records/horizon/THEORY.md). On 17,863 real solar reports we deliberately hid part of the link between already scored entries. Under next-day recovery, daily gains left the minimum number of reports needed to erase the advantage unresolved in 42 of 60 comparisons. Keeping both error totals reduced that count to six. Adding the current reading resolved those six. All 360 signs at the six original rates were fixed even in the first case. [Scope, limits and replay](reproduce/records/access/join/README.md).

## Start with your question

| I want to… | Start here |
| --- | --- |
| Check the paper | [Guide and commands](reproduce/records/models/README.md) · [Windows and Linux receipts](reproduce/records/models/verified.json) · [Source terms](reproduce/records/access/RIGHTS.md) |
| Score my predictions | [Independent CSV example](reproduce/records/access/SCORING.md) · [Ordered backups](experiments/records/TOOL.md) · [Other tasks](reproduce/UPDATES.md#enter-a-new-forecast) |
| Change the user or the loss budget | [Exact solver](reproduce/records/horizon/SCORING.md) · [Assumptions](reproduce/records/horizon/METHODS.md) · [By lead](reproduce/records/leads/GRID.md) |
| Decide which inputs to keep | [Outcome-free planning](reproduce/records/paper/ARCHIVE.md) · [When deletion suffices](reproduce/records/paper/BASELINE.md) |
| Compare selection rules on later dates | [Findings and costs](reproduce/records/horizon/RESULTS.md) · [Selection and clocks](experiments/records/DESIGN.md) |
| Recover earlier versions | [23-page paper and check](reproduce/records/review/README.md) · [Earlier studies](reproduce/records/paper/RELEASE-RECORDS-20261216.md) |

**Try a decision from the repository.** In a main checkout with CPython 3.11 the first command reads the calendar and predictions. The second adds outcomes and checks all 8,192 missing sets for one electricity forecast. Both work offline with the standard library.

```sh
python -IBS reproduce/records/paper/try_archive.py --plan-only
python -IBS reproduce/records/paper/try_archive.py
```

Or extract the [29 KB example](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-Example.zip) and open `Try.html`. Remove 6 and 7 April. One local improvement becomes a loss in an alternative completion. The pooled decision stays the same. [Work it out by hand](reproduce/records/paper/EXAMPLE.md).

**Before requesting a worst case.** The ordered-forecast scorer can replay specified missing IDs even when sources interleave. With up to 14 exposed reports it can enumerate the worst set. Above 14 it needs NumPy and each nonzero interaction must span consecutive releases in time order. The limit concerns the whole exposed roster, even if the budget is two. [Check your case](reproduce/records/leads/SCORER.md)

[Benchmark scope](#datasets) · [Related benchmarks](#related-benchmarks) · [Data rights](reproduce/records/access/RIGHTS.md) · [Source credits](reproduce/records/access/CREDIT.txt)

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link, including in adaptations, and require the same attribution and onward requirement in further sublicences. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalog](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Preserve source notices with all components.


<details>
<summary>Earlier paper, six-task findings, and their original reproduction paths</summary>

### What does a forecast update add?

[Read the previous paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Complete offline package](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip) · [Explore the evidence](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Explore.html) · [Reproduce](reproduce/transfer/history/README.md) · [Submit forecasts](experiments/transfer/ADAPTER.md) · [Fixed version](reproduce/transfer/history/RELEASE-HISTORY-20261216.md) · [Earlier work](#earlier-paired-checks)

A service already predicts solar activity from past readings. Should it also use today's forecast? A single bulletin supplies three forecasts. If it arrives late, all three uses can disappear together.

**The same errors can give opposite decisions.** Take the 981 recent reports with all three leads. Even if the 200 most helpful reports arrive late, adding the forecast to the history model saves **0.078** solar flux units of mean absolute error per scheduled use. Keep every paired error by lead and month but discard which forecasts came together. The same data summary now permits a **loss of 0.020**.

![The first report budget that can erase the gain falls from 220 to 196 without the links. In an earlier simulation the corresponding change is from 365 to 310.](reproduce/action/figures/matching.png)

*Shading marks budgets where preserving the file links changes whether improvement is guaranteed. The earlier panel simulates access from printed times. Neither archive establishes delivery to a receiver. [Numerical records](https://github.com/ZubinZhou/SpaceWx-Bench/tree/425a7799814a8061468a4c4bcdcb82a35510a338/companions/action/results) · [What a smaller summary can preserve](reproduce/action/kit/EVIDENCE.md)*

SpaceWx-Bench links six space-weather tasks to the decision schedule, versions, alternative forecasts, backups and shared outcomes. It lets you test whether an update adds information to a model, whether adoption beats a strong alternative and whether the conclusion survives missing inputs or outcomes. The two questions about the model and the alternative can have different answers.

**Does this also happen in other archives?** Take a fixed update rule and compare it to the latest reading. On 4,574 later Belgian reports, the first failure budget that can erase the gain is 292 reports with the actual links and 250 after those links are removed. A gap occurs in five historical panels across both centers. No single failure rate reproduces the conflict in more than two. Of 48 full years counted by archive, 30 show it under the original conventions. If a report misses today’s deadline, can it inform tomorrow’s forecast? The gap recurs under both answers in 27 years. [History check](reproduce/transfer/history/kit/HISTORY.md) [Transfer results](experiments/transfer/RESULTS.md) · [Limits of a common rate](experiments/transfer/RESOLUTION.md)

**The original message matters too.** On 664 of 4,022 matching earlier Belgian dates the historical table would allow a forecast by 13 UTC even though its bulletin fails the printed timing rule. The three predictions match. Replacing the latest US bulletin with two alternative products also changes both coverage and measured gain. Four days account for 80% of the net drop. The simultaneous month and quarter intervals include zero. The historical clocks do not establish receipt. [Time comparison](reproduce/transfer/history/kit/CLOCKS.md) · [Two exports of the same table](experiments/transfer/TABLE.md)

Download and open `Explore.html` from the [complete package](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip) or the [viewer alone](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Explore.html). Try 250 missed files and then 5%. See [the small transfer study](experiments/transfer/README.md) or [the two-report example](reproduce/transfer/history/kit/README.md#work-on-a-different-problem). The previous US viewer becomes available at `out/action/Start-here.html` after the audit.

| Question | What we found | Inspect |
| --- | --- | --- |
| Which records must stay together? | On 3,012 scheduled uses, erasing the history model's gain takes 220 whole files, 216 if uses can be lost selectively and 193 with a separate list at each lead. The complete-file comparison above asks a different question. | [Three failure rules](experiments/action/METHODS.md) · [Check a matching](reproduce/action/kit/matching.py) |
| How much does a validation filter change? | Requiring complete inputs changes the selected learner or stream in 20 of 45 years for Dst. Kp and storm entry each change 15 times but change the actual input in only one and eleven years respectively. Joint bands do not establish a better selector. | [Choices on later years](experiments/action/RESULTS.md) |
| Does one date range settle it? | Whole files cost more than separate lists in all eleven target years. A stronger simultaneous half-size reversal example fails to repeat in any of the eleven. | [Periods and qualifications](experiments/action/RESULTS.md) · [Earlier reversal test](experiments/audit/EVIDENCE.md) |
| Is public access evidence of delivery? | Three of 985 recent files were independently captured by the decision deadline. Even counting them as received, the best case needs at least 62 further confirmations to guarantee a positive gain. | [Source clocks](experiments/action/SOURCES.md) |
| Does the first usable forecast account for the benefit? | On Wind, 42 verified first forecasts contribute 0.592 nT² of the mean gain. A stronger backup cuts that contribution to 0.062. | [Wind comparisons](experiments/fractions/RESULTS.md) |
| Can less of an update be safer? | On Solar Orbiter, half the speed update beats holding for every missing value in 125–1,000 km/s. The guarantee fails for the full step, a wider range and the reverse mission. | [Transfer and bounds](experiments/fractions/RESULTS.md) |
| Does more detail improve storm timing? | A three-hour Kp profile detects 39 versus 8 storm days in 2023–25. False alarms rise to 77 from 7. A warning-count control leaves the timing benefit uncertain. | [Bulletin and phase controls](experiments/fractions/RESULTS.md) |
| Do two services support the same fraction? | Only in 2023–25 does an interior fraction of a flare probability update beat both endpoints for every permitted label in both schedules. The sampling comparison of the full updates remains uncertain. | [Shared labels](experiments/fractions/RESULTS.md) · [Try your own](experiments/fractions/CERTIFICATE.md) |
| Can the same late files overturn several results? | With an extra delay of up to 3,542 seconds per file, the hardest of ten radio comparisons takes 209 files to reverse. All ten together take 230. A single continuous outage cannot reverse all ten at that cap. | [Joint replay](experiments/joint/README.md) · [Proofs and independent entry](experiments/joint/METHOD.md) |
| Can a shared file change two tasks without changing the attainable fraction? | With Kp and flare guidance the shared sign change takes more files in all four panels. The largest common percentage is unchanged. | [Data and results](experiments/audit/EVIDENCE.md) · [Try a bulletin rule](experiments/audit/PARTICIPANT.md) |
| Is it better to update Dst or solar wind? | Of a tree model's net advantage for Dst in disturbance occupancy, 96.7% comes from 1975–96. With complete inputs the two choices nearly tie, but each still helps after the other is present. | [Coverage and eras](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/results/storm) · [Four information sets](reproduce/paired/README.md) |
| Is the new radio forecast useful? | At 21 h the prediction loses to carrying the observation forward on average. Adding it to an observation-history model reduces error. The improved model still trails persistence. | [Paired learning task](experiments/increment/README.md) · [Changing the number in a fitted rule](reproduce/radio_entry/revisions.md) |
| Does continued fitting help? | At 45 h both an adaptive split by direction and a fixed rule beat a global blend. Further gains from refitting within groups remain uncertain. Neither rule consistently beats all strong alternatives. | [Fixed and frozen controls](experiments/direction/README.md) · [93 comparisons](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/increment/joint/direction/bands.csv) |

![Three observed data streams showing an SDO/AIA 193 Å solar image, the May 2024 Kyoto Dst storm profile, and September 2025 radial solar-wind speeds from Solar Orbiter and Parker Solar Probe.](docs/assets/benchmark-observations.png)

*Examples of real observations. The panels use separate historical periods. Gaps in the spacecraft traces are missing or filtered measurements.* [Figure sources and credits](docs/assets/benchmark-observations.md)

## Four tests of partial updates

[Results and limits](experiments/fractions/RESULTS.md) · [Reproduce the four tasks](experiments/fractions/README.md) · [Try a forecast pair](experiments/fractions/CERTIFICATE.md)

What survives a stronger fallback, an unobserved wind speed, a warning budget or disputed flare dates? A common target and one verification per outcome make these retrospective comparisons auditable. The earlier manuscript and its evidence remain available.

## Reproduce the main comparisons

This subsection uses the preceding six-task paper. For the new archive study and combined checks, [use the records edition](reproduce/records/paper/README.md).

Download the [complete package](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip). Verify SHA-256 `746a70b1bce20f80b62b84c641da57ec2917f293c7d65a9de127915c9ca45ec4`. Extract to a short path. With CPython 3.11 run `python -IBS check.py out` and inspect `out/complete.json`. The [version guide](reproduce/transfer/history/README.md) covers numerical replay, independent submissions, data rights and the separate source audit. [Rebuild from individual public files](reproduce/transfer/history/RELEASE-HISTORY-20261216.md#recover-without-the-combined-zip) · [Transfer data and tables](experiments/transfer/README.md) · [US models and AWK submission](reproduce/action/README.md)

Use the preview and source at the archive root. The byline and author approval remain pending. The [preceding US and six-task edition](reproduce/action/RELEASE-20261215.md), [shared-delay study](reproduce/audit/RELEASE-20261215.md), [earlier six-task package](reproduce/six/RELEASE-20261215.md) and original releases keep their own protocols, evidence and results.

### Earlier paired checks

Download the [Evidence ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/paper/SpaceWx-Bench-Evidence.zip) and check SHA-256 `18b3c7515f4e5cbcb42d3d60c0be7ca1effa12babcf5873765e763588afb6bc1`. Extract the outer archive into a short writable directory. With CPython 3.11, run `python -IBS check.py audit` there. The standard library is enough to build 19 table files and trace selected claims. See `audit/complete.json` and [the offline guide](reproduce/EVIDENCE.md) for score replay and model entry.

For an independent arithmetic check without extraction or package installation, save [read_scores.py](reproduce/read_scores.py) alongside the Evidence ZIP and run `python -IBS read_scores.py SpaceWx-Bench-Evidence.zip`. The [guide](reproduce/READ-SCORES.md) explains how it reconstructs the scores and checks the training equations.

### Run only the two focal studies

Verify the [Review ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/revisions) against SHA-256 `1ff71f23affddd20c2c33da60fba3f5dbba5919f18bf471ae2f0f90679bff24f`. Extract the outer archive to a short path. With CPython 3.11 on Windows x64 or Linux x86-64, in a fresh virtual environment inside the extracted folder run

```sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r requirements.txt
python -B review.py work
```

Check `work/complete.json`. The replay runs offline once wheels are installed. It checks 33 CSVs and generates ten tables for the two focal studies. The data needed for this route are in the ZIP.

- [Step-by-step instructions, figures and D6 refitting](reproduce/radio_entry/README.md)
- [Chronological D6 entry](reproduce/radio_stream/README.md) sends a test row only after the preceding prediction. The file API also remains available.
- [D2 from versioned original observations](reproduce/COVERAGE.md) includes a 51-year route without the 2026 input.
- [Source, reference rows and the printed claims](reproduce/ARTICLE.md) covers the complete manuscript. Do not mix packages from different analyses.

### Earlier policy and forecast controls

[**Download the offline study kit**](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/value/SpaceWx-Bench-Value.zip) · [Integrity and scope](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/value) · [Full instructions](reproduce/VALUE.md)

For D2 from provider files, read the [observation replay correction](reproduce/VALUE.md#reissue-d2-from-observations) before using the weight runner. The original offline package is unaffected.

Use Python 3.11 with NumPy 2.2.6 and threadpoolctl 3.6.0. From the extracted directory, run the following offline with a new destination.

~~~sh
python -B reproduce/check_value.py run
~~~

The kit runs forecasts from dated records, evaluates policies, checks delay sensitivity, and recreates five main tables. It includes the four original packages. Reissuing models from provider observations and refitting are separate workflows with additional dependencies.

## What is a forecast update worth?

- **[Choose a new day of data](experiments/refresh/README.md)** for D2. Use the [offline ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/refresh/SpaceWx-Bench-Refresh.zip) to submit a policy, [enter a new model](experiments/refresh/entry.md), or inspect [the paired results](experiments/refresh/evidence.md). These experiments simulate delays on processed archives. They cannot establish operational skill.
- **[Allow individual files to arrive late](experiments/arrival/README.md)** for D4–D6. Reconstruct each date from archived messages. Compare a forecast to the observation printed in that file. See the [estimates and controls](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/arrival).

## Additional tasks

- **[D6 solar radio flux](experiments/radio/README.md)**. Forecast the reported 10.7 cm solar flux from dated observations and issued forecasts. Use the [offline package](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/radio/SpaceWx-Bench-Radio.zip) to enter predictions sequentially or [inspect the scores](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/radio). The choice of which observation is available can reverse a comparison at the same deadline.
- **[Inspect a forecast archive](experiments/inspection/README.md)**. When timestamps or observations are incomplete, choose which records to recover to establish two rankings. [Offline package](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/inspection/SpaceWx-Bench-Inspection.zip) · [Results and bounds](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/inspection)

</details>

<details>
<summary>Earlier D5 quick start and portable examples</summary>

For the two missing reports, see [the electricity example](reproduce/records/paper/EXAMPLE.md). The following is a separate D5 example using the original deadline tasks.

Run from the source root with Python 3.11. The first example needs only the standard library and the files in this checkout.

```sh
python -IBS reproduce/schedules.py --check
python -IBS reproduce/bulletins.py --task D5 --period 2026 --out .replay/flare
```

Inspect `.replay/flare/decisions.csv`. With a five-minute allowance, the last scheduled update changes the forecast probability on 39 of 273 days. The paired Brier difference is about −0.00277 with an interval crossing zero. Use a fresh output directory for every run.

| Goal | Entry |
|---|---|
| Explore a historical forecast correction | [Rebuild a small database](reproduce/PORTABLE.md#trace-an-archived-correction) |
| Train on dated examples | [Probability forecasts](reproduce/PORTABLE.md#try-a-chronological-prediction-problem) · [Single-lead regression](examples/fit/README.md) |
| Add your own forecasts | [27 template descriptions](benchmark/update-tasks.json) · [Choose a scorer](reproduce/UPDATES.md#enter-a-new-forecast) |
| Try the deadline tasks with no repository checkout | [Download ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/updates/SpaceWx-Bench-Deadlines.zip) · [Read examples](reproduce/PORTABLE.md) |
| Check missing files or observations | [Timing examples](examples/archive-timing/README.md) · [Shared observations](examples/shared-verification/README.md) |
| Reconstruct results | [108-table subset or 156-table replay](reproduce/UPDATES.md) · [Input terms](docs/UPDATE-SOURCES.md) |

</details>

## Datasets

A scheduled forecast, a distinct target and a complete three-lead report have different counts. The paper identifies which is used for each question. The counts below include the earlier evaluation calendars. See the [per-lead roster](benchmark/update-tasks.json) and [cross-archive panels](experiments/transfer/RESULTS.md).

| Study | Target | Leads or deadlines | Calendar |
|---|---|---|---|
| D1 | Near-Earth magnetic field magnitude from Wind | 24, 48, 72 h | 2,076 scheduled forecasts |
| D2 | Dst, Kp and Dst threshold entry | 24, 48, 72 h, entry to window end | Registered Dst, three rolling periods and within-year forecasts for 1975–2025 plus January–September 2026 |
| D2 + D4 | [Kp ≥ 5 probability](experiments/replication/README.md) for the same three-hour bin | 24, 48, 72 h before bin start | 43,416 dated rows under three clocks. At 72 h the short bulletin has no coverage |
| D3 | Local radial wind speed, trained on the other mission | 24, 48, 72 h | 1,566 forecasts toward Solar Orbiter and 2,421 toward Parker Solar Probe (818, 807 and 796 by lead) |
| D4 and D5 | Three-hour Kp and daily R3+ probability, verified with X1+ peaks | Four twice-daily slots across two dates | 49,284 scheduled decisions in 2023–September 2026 |
| D4 daily maximum | Largest of eight Kp values in one UTC day | 72, 48, 24 h **before day start** | 4,107 decisions with weekly and short forecasts |
| D5 daily extension | Probability of an X1+ peak | 72, 48, 24 h **before day end** | 15,063 decisions from 2013 through September 2026 |
| D6 | [Observed 10.7 cm solar radio flux](experiments/radio/README.md) | 24, 48, 72 h to measurement midpoint, with a separate start-of-window study | 5,021 days, 8,490 held-out learning keys and 24 forward folds |
| D6 dated reports | [US and Belgian solar radio forecasts](experiments/transfer/README.md) | 21, 45, 69 h (US) and 7, 31, 55 h (Belgium) to nominal 20 UTC | 58,161 scheduled uses on five overlapping panels. The report-level comparison keeps complete triples. |

The [multi-horizon calendars](docs/UPDATES.md#multi-horizon-calendars) specify which records overlap. A daily maximum forecast cannot locate a three-hour peak. In the [Kp exercise](experiments/outlook/README.md) the weekly forecast makes three full days possible. An [evening forecast](experiments/seven/protocol.md) gives both a trajectory and a daily aggregate. On 2,568 matched paths, masking the trajectory and keeping a compatible aggregate determined 96 strict rankings. [Changing the version](experiments/evening/revisions.md) can invalidate such inferences.

## Single-lead reference

<details>
<summary>Original schedules, baselines and event extensions</summary>

The following schedules retain the original primary leads. Their counts differ from those of the [forecast updates](docs/UPDATES.md) above and the [input-filtered release](reproduce/README.md#original-v110-release).

From the repository root, print issue counts and splits using Python 3.11 and the standard library. This checks the four submission templates without downloading data.

```sh
python -B reproduce/dataset_catalog.py
```

**Try a missing observation.** With NumPy and SciPy installed, the following examples need no data download.

```sh
python -B benchmark/joint_bounds.py examples/shared-verification/example.csv --limits 125 1000
python -B examples/shared-verification/one_reading.py
```

In the first example B can win under either backup in isolation, but the same missing speed cannot make B win twice. In the second, the largest forecast disagreement occurs at a time when no possible observation can decide the contest. [Examples and interpretation](examples/shared-verification/README.md)

[Check the ranking calculations offline](reproduce/CALENDAR.md#verify-joint-rankings-offline) with `python -B reproduce/check_geometry.py`. The test compares the numerical solver with exact arithmetic in 384 synthetic cases.

| To do this | Start here |
|---|---|
| Inspect variables, sample counts, splits and time conventions | [Data guide](docs/DATA.md) · [JSON catalog](benchmark/datasets.json) |
| Fit your own predictor on one dataset | [One-dataset replay](reproduce/CALENDAR.md#run-one-dataset) · [Example with nine splits](examples/fit/README.md) |
| Evaluate forecasts without using our training code | [New submission from inputs](examples/calendar-external/README.md) · [Scoring guide](reproduce/CALENDAR.md#submit-a-forecast) |
| Check comparisons without shared issues | [Disjoint submissions on all four directions](reproduce/CALENDAR.md#when-submissions-never-overlap) |
| Compare backup policies or possible rankings | [Compare entries](reproduce/CALENDAR.md#compare-two-fallbacks-or-several-entries) · [Which verification to recover](reproduce/CALENDAR.md#prioritize-missing-verifications) |

Submit `issue_utc,target_utc,prediction` as a CSV. Omit a row to abstain. The evaluator keeps the full schedule. Do not feed test labels or future availability to a predictor.

### Continuous core datasets

| ID | Application | Topic | Data type and source | Target | Lead | Scheduled / verified · test split |
|---|---|---|---|---|---:|---|
| **D1** | Magnetic field forecasting | Near-Earth solar wind | Wind time series, optional SDO images | Field magnitude (nT) | 72 h | 692 / 671 · 4 yearly folds |
| **D2** | Dst forecasting | Geomagnetic disturbance | OMNI2 time series, optional SDO images | Kyoto Dst (nT) | 24 h | 8,760 / 8,760 · 3 yearly folds |
| **D3** | Wind speed transfer | Inner heliosphere | Spacecraft time series and orbits | Local radial speed (km/s) | 24 h | PSP → Solar Orbiter · 522 / 419 · 6 orbits<br>Solar Orbiter → PSP · 818 / 349 · 11 orbits |

The arrow points from the training mission to the test mission. PSP denotes Parker Solar Probe. Lead is the time from forecast issuance to the start of the target hour. It differs from the spacing between forecasts. The [calendar definitions](docs/DATA.md) specify each input window and schedule.

### Separately scored event extensions

| Extension | Data type | Data sources | Forecast target | Evaluation counts |
| --- | --- | --- | --- | --- |
| **SEP** | Time series + event labels | GOES (NASA CLEAR-SRAG) · NOAA RSGA | Next-day proton-event onset | 830 labeled days · 616 eligible · 21 strict onsets |
| **CME** | Event records | NASA CCMC DONKI / WSA–ENLIL · in situ shock records | Near-Earth shock arrival | 58 shocks · 39 timing pairs · 16 qualifying updates |

SEP requires 72 quiet hours. CME includes confirmed single-source shocks. [Dataset sources and credits](SOURCES.md)

## What the evaluation changes

**Direct skill and service performance answer different questions.** Score direct forecasts on shared measured dates. Then specify the backup for missed forecasts and score each complete service on all measured dates. Keep any remaining missing observations explicit.

* **Decisions.** In a 1976–84 Dst replay, scoring every scheduled issue during validation changed 27 of 36 quarterly choices and cut test RMSE by 2.182 nT when gaps were filled with the last Dst value. Letting the same tree route incomplete inputs reduced the change to 6 of 36 choices and the gain to 0.005 nT, with an interval spanning zero. [Backup comparison](experiments/dst-history/decision/backup/README.md)
* **Storms.** On the 2023–25 Dst grid a complete-input filter removed eight of 16 targets at or below −200 nT. All eight were from the same storm. [Input selection](experiments/calendar-selection/README.md) · [Separate image analysis over 210 storm hours](experiments/storm-grid/README.md)
* **Missing observations.** One unknown speed must take the same value across all comparisons. Enforcing this ruled out 81 of 586 otherwise possible pairs of first-place services across 100 related schedules. Yet 77 of the excluded pairs could still come within 1 km/s of first place on both policies. [Joint rankings](experiments/time-transfer/README.md)
* **One additional reading.** Of 443 unresolved simulated D3 outages at midnight, 136 could never be settled with one measurement under the stated bounds. Only 262 could be settled using actual hidden readings. Choosing the target by a simple median rule settled all 262. On real gaps the instrument audit recovered no labels. [Controls](experiments/review-intervals/controls/README.md) · [Archive check](experiments/review-intervals/support/README.md)

![D3 at midnight has 443 unresolved windows, 307 potentially decidable and 262 actually attainable. D2 recoveries settle fewer than four percent of unresolved windows.](docs/assets/review-intervals.png)

See [results and limitations](docs/RESULTS.md) for alternate periods, image age, missing inputs in training, forecast delivery, masking, Ap bulletins and sensitivity to individual storms. Overlapping windows reuse observations. The results describe historical archives. They cannot establish input availability in real time.

## Reproduce the results

For forecast updates, use the [replay instructions](reproduce/UPDATES.md) and [result inventory](benchmark/update-results.json). The full study includes 156 tables. The smaller check rebuilds 108 offline. Neural rescoring uses archived predictions. Model fitting and independent raw-input checks are separate options.

For the [earlier single-lead paper](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/paper), use the [locked Python 3.11 CPU environment](reproduce/VERIFY.md) from a fresh checkout.

```sh
python -B reproduce/replay_paper.py --run .replay/audit
```

This checks 371 input identities, rebuilds the calendars, fits the baselines and verifies 75 tables. Look for `passed` in `.replay/audit/paper-verification.json`. See the [complementary experiments](reproduce/STUDIES.md) for five decision tables, the MagNet refit, instrument audits and rescoring of Ap, image-age and storm results. [Check the manuscript tables](reproduce/TABLES.md) to run the two sensitivity studies, rebuild 66 rows and verify the two event cohorts. [Regenerate all 11 figures](reproduce/FIGURES.md) in a separate plotting environment. Image feature extraction is separate. Both Windows and Linux checks were run by the authors. [Report a reproduction](reproduce/VERIFY.md#report-a-reproduction)

The [original replay](reproduce/README.md#original-v110-release) uses input-filtered rosters and retains the 26 original score rows. Its sample counts differ from the schedules above. [Versioned archives](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/MATERIALS.md) · [Experiment guide](experiments/README.md)

</details>

## Related benchmarks

[WeatherBench-X](https://weatherbench-x.readthedocs.io/en/latest/how_to/forecast_latency.html) can select a forecast under an assumed delay. [NASA's Swift challenge](https://ccmc.gsfc.nasa.gov/swift-challenge/plots/f107_dashboard.html) compares solar radio flux forecasts. SpaceWx-Bench asks what would replace a specific missing input, which other uses have to change with it, and the smallest set of files that can erase a measured improvement. These tests can transfer to another archive if it preserves the necessary links.

[SuryaBench](https://www.nature.com/articles/s41597-026-06552-5) provides six heliophysics applications including near-Earth background wind speed. D1 predicts field magnitude. D3 tests transfer of local radial speed across spacecraft. [NOAA MagNet](https://www.drivendata.org/competitions/73/noaa-magnetic-forecasting/) evaluates current- and next-hour Dst. The rolling D2 study uses 24, 48 and 72 hours. Our [MagNet replay](experiments/magnet/README.md) checks unequal coverage on the official test period.

Flare comparisons already use common samples and handle missed forecasts. SpaceWx-Bench also tracks dates excluded before submission, tests decisions in later periods and checks which rankings share a feasible set of missing observations. [Barnes et al.](https://doi.org/10.3847/0004-637X/829/2/89) · [Leka et al.](https://doi.org/10.3847/1538-4365/ab2e12)

## Citation and data terms

For the current paper give the commit of the [replication guide](reproduce/records/models/README.md) and the [SHA-256 of the article kit](reproduce/records/models/verified.json). The earlier [records edition](reproduce/records/paper/RELEASE-RECORDS-20261216.md) includes the original six-task results. See the [term-by-term source notes](experiments/records/RIGHTS.md). Earlier editions remain under their own terms.

Project code is MIT licensed. Use the [combined credits and data conditions](reproduce/transfer/history/kit/SOURCES.md), [earlier US study credits](experiments/action/SOURCES.md) and [additional source terms](docs/UPDATE-SOURCES.md). Keep project and source URLs for [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/) and the [ROB forecast table](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Record the exact source commit, calendar or original roster, and fallback used. Cite the benchmark and the providers whose observations or checkpoints you use. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
