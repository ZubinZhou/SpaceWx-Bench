# SpaceWx-Bench

[Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Get the offline starter](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Start.zip) · [Task registry](docs/TASKS.md) · [Data terms](SOURCES.md)

**What changed the model score?** A full day of solar wind observations in the SuryaBench release covers 74.5% of the overlapping Dst forecasts but only 43.1% of severe storm times. On those calls the LightGBM advantage over ridge drops from 0.610 to 0.007 nT with all predictions held fixed. Exchanging the three common input fields on the retained calls changes either RMSE by less than 0.001 nT. Most of the shift occurs in 2024. The filtering rule is our downstream test.

SpaceWx-Bench aligns 67,028 forecast requests across seven tasks with the inputs available at issue time and the outcomes used for scoring. Three linked evaluations reuse those records to score warnings and track fallback choices. The linked calendars record 33,935 options for 17,516 decision keys.

![Dst forecast coverage and the model gap under four history requirements](paper/atlas.png)

[Reproduce this test](experiments/comparisons/external/README.md) · [Compare models and inputs](experiments/comparisons/README.md) · [Coverage and model effects](experiments/comparisons/matrix.csv) · [Rebuild a Kp lookup](experiments/comparisons/code/links.py)

## Start here

**No Python needed to explore the results.** Extract the starter and open **Explore.html**, or save [the standalone viewer](Explore.html) locally. Try Tree and Variable in 2025. Switch from counting hits to crediting each hit with 48 hours of false alarms. The two services exchange places. [Inspect the calculation](experiments/findings/README.md).



Four development tasks and three service evaluations run offline after setup. Extract the [pinned starter](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/d4f01b51bf1f0b830b77b38828dd7f6145172faf/kits/SpaceWx-Bench-Start.zip) or use this checkout with Python 3.11 and NumPy 2.2.6. Run from the directory containing start.py. Choose a fresh output path.

~~~sh
python start.py --inspect
python start.py --out first
~~~

Open **first/scores.csv**. D7 measures probability error. R1 counts extra timely detections relative to Linear. In 2025 the default example ties on the intact archive. Depending on which files are missing, the difference ranges from −2 to +5 hits.

| Goal | Start here |
|---|---|
| Trace that range to the files and events behind it | [Walkthrough notebook](walkthrough.ipynb) or [command line](START-HERE.md#try-a-second-adapter) |
| Enter a model | Edit a copy of [guide_model.py](guide_model.py) for D7 and R1, or [example.py](example.py) for the other tasks |
| Rebuild D1–D3 | Use a full checkout and [edition-checked upstream inputs](docs/ACCESS.md) |
| Identify the release and data terms | [Versioning, attribution and corrections](docs/RELEASE.md) |

## Reproduce the results

[Paper guide](paper/README.md) · [Seven-task results](experiments/resource/README.md) · [Added baselines and earlier windows](experiments/atlas/README.md) · [Data card](docs/DATA_CARD.md) · [Metadata](docs/dataset.jsonld)

Use fresh output directories. Extracting tables needs only the standard library.

~~~sh
python benchmark.py tables --out tables
python benchmark.py audit --out review
python benchmark.py enter D7 --out development
python benchmark.py enter R2 --out alerts
~~~

For a new service, inspect **alerts/report/summary.csv** and replay a limiting case from **alerts/report/witnesses.json**. The scorer applies the same file losses and alert rules to both services.

Open **review/README.md** for the version audit and replay. **tables/table3.csv** reconstructs the 13 displayed panels and 102 numeric entries of Table 3. **tables/cells.csv** identifies the source of each entry. In **tables/matrix.csv**, compare history with TimesFM, bolt and chronos2 on the same available target history. The other ridge can use all allowed task predictors. [Edit one model file](experiments/value/entry.py) and pass it with `--model my.py`. D4–D7 and R1–R3 work offline after setup. D1–D3 need a full checkout and [verified upstream editions](experiments/value/README.md#which-editions-can-i-obtain).

[Task registry](docs/TASKS.md) · [All folds](experiments/resource/registry.csv) · [Image-only Surya comparison](experiments/resource/surya/README.md) · [CSV interface](experiments/certify/README.md)

| Development task | Verification | Reliability evaluation |
|---|---|---|
| D1 Wind field magnitude | RMSE at 72 h | — |
| D2 Dst | RMSE at 24 h | — |
| D3 Cross-spacecraft speed | Orbit-weighted RMSE in each direction | — |
| D4 Kp bulletin updates | Brier by cycle, clock and label | Supplies the outlook matched to D7 |
| D5 Flare outlooks | Daily X1+ probability | R2 merges three updates and uses matched training rows |
| D6 F10.7 | MAE at 21, 45 and 69 h | R3 keeps complete issues |
| D7 Combined Kp | Brier at 24 and 48 h | R1 pairs leads and counts one hit per event |

The [join table](experiments/resource/bridge.csv) maps each development decision to its test option count. R1–R3 correspond to stored codes T1–T3. D7 uses KP in the development CLI. The legacy all and matrix commands retain the wider D5 training fit.

## Which cases entered the score?

On Solar Orbiter, PatchTST beats ridge by 5.53 km/s on all 419 verified targets. Among the 304 with complete histories, ridge wins by 3.61 km/s. [Inspect both directions](experiments/comparisons/modern.csv).

The [transfer comparison](experiments/comparisons/transfer.csv) retains every scheduled request. Unverified outcomes stay out of the loss. Missing inputs remain in the primary evaluation. The reversal on Solar Orbiter persists under equal weight per row. None of the three time-series models switches sides in the reverse transfer.

![Ridge advantage changes with sample selection and transfer direction](paper/backup.png)

## More information or a better model?

For Dst, making the 18-hour history six hours more recent reduces ridge and LightGBM errors by 0.930 and 0.882 nT. Both improve in all three years. For the Wind magnetic field, extending the history from six to 24 hours changes which model leads. [Input windows and intervals](experiments/comparisons/windows.csv) · [Reference losses](experiments/findings/matrix.csv)

![Paired RMSE changes on the Wind and Dst tasks](paper/inputs.png)

## What happens to the warnings?

The newest eligible outlook accounts for most of the gain over the native Kp model. Adding it yields 10 extra detections and 423 extra false hours across two windows. A single file can also replace another issue. Given the target and printed-time filters, the [WeatherBench-X selector](experiments/comparisons/external/replay.py) recovers all 21,557 ordered Kp links, including 12,539 backup references. [Check the file counts](experiments/comparisons/links.csv) · [Compare scores, hits and false hours](experiments/comparisons/translation.csv)

![Kp input contrasts and their warning costs](paper/flare.png)

For flare days the [missing forecast rule](experiments/comparisons/zero_rule.csv) changes mean Brier loss in different directions in the two windows. For radio flux, neglecting later uses of the same file changes first place for 10,715 of 287,840 two-run placements in a seven-service check. The [average cost](experiments/comparisons/regret.csv) is just 0.000148 sfu.

## Which rankings hold?

For R1, 28 of 110 hit comparisons stay strict across the default interruptions. None retains the original direction in 95% of 999 resamples of 27-day blocks. Removing unmatched bulletin slots on their actual dates reverses only one hit comparison. Those slots describe archive differences. No receiver logs are available to estimate outage frequencies.

Holding the validation false-alert count fixed while changing the lead allocation preserves 12 of the 28 comparisons under all three settings. At 48 false hours per hit, 18 agree with hit order, nine become unresolved and one reverses. [Matched comparisons](experiments/findings/matched.csv) · [False alarm tradeoffs](experiments/findings/costs.csv)

[Inspect the archive comparison](experiments/atlas/archive/common.csv) · [Comparison with prior resources](experiments/value/COMPARISON.md)

## Supporting datasets and controls

The development splits and upstream studies below support separate experiments. Use --per-lead with KP demo or compare for a separate allowance at each lead. This control yields 17 strict leads among 30 core comparisons. Joint calibration is the default in the repository and comparison kit.

## Start with a question

| I want to… | Start here |
|---|---|
| Score forecasts offline | [Starter ZIP](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Start.zip) · [First score](#get-a-score-offline) |
| Compare my model against another | [Input and CSV contract](experiments/unified/README.md#bring-a-forecast) · [Comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Start.zip) |
| Check the paper's claims | [Reproduce the three-task study](experiments/unified/README.md) · [Table map](paper/README.md#locate-the-evidence) |

## Choose a track

| Goal | Inputs | Where to begin |
|---|---|---|
| Train on chronological splits | D1–D3 need matching upstream files. D4–D6 and linked Kp use offline records. | [Task sizes, labels and clocks](docs/DATASETS.md) · [13 splits](experiments/development/manifest.csv) |
| Compare baselines | Ridge, tree and neural results with matched calendars | [Model guide](experiments/neural/README.md) · [Costs](experiments/neural/results/cost.csv) |
| Replay shared outages | Kp warnings, D5 flare days and D6 radio flux | [Export features, submit a CSV and replay](experiments/unified/README.md#bring-a-forecast) |

## Per-lead control experiments

Two services issue the same probabilities on every intact Kp call. Change only what happens when an older bulletin becomes the active input. Either service can now win. At 48 false-alert hours per timely detection, their score difference ranges from **−24 to +48** equivalent hours in the 2025 window and **−18 to +93** in 2026. The sign change concerns the combined score. [Check the backup example](experiments/certify/options/README.md) or [train from versioned CSVs](experiments/certify/options/README.md#use-the-version-export-with-your-own-model).

**Per-lead thresholds, six services.** Separate score ranges certify 8 of 30 strict detection leads. Accounting for the [files each event depends on](experiments/certify/shared/method_summary.csv) recovers all 17 found under shared outages, but only 19 of 30 exact worst margins. [Read the paper and check each table](paper/README.md#locate-the-evidence).

**When does intact ranking miss every winner?** At equal list size, Top-K loses on at least one legal list in 11 of 48 historical settings. Ten occur at the strictest validation cap and none at the default 5%. Five persist without Base as a candidate. [Check the same-window comparison and threshold controls](experiments/certify/rosters/README.md).

When screening on [shifts of archive gaps](experiments/certify/replay/README.md), using a backup changes which services survive screening. This control uses archive shifts for selection as well as evaluation. Its 2025 shortlist matches intact Top-K.

## One outage, two ways to judge a forecast

In the 2025 geomagnetic warning replay, Residual detects **29** episodes to Linear's **26**. Remove 19 shared files and that becomes **24 to 25**. Residual also covers **126 fewer false target hours**. The same outage changes the detection ranking and shows why the cost of false alerts matters.

Give one timely hit the value of 48 false-alert hours. Comparing services on the same outage instead of allowing each its own worst or best list narrows the shortlist from **3 to 2** in 2025 and **5 to 2** in 2026. The 2025 exclusion has only six hours of margin. [Inspect all 24 settings](experiments/certify/options/tables/grid/gates.csv). On [radio flux](experiments/certify/options/tables/d6/summary.csv), sharing files within each lead already gives the same shortlist as sharing across leads.

From the checkout or extracted comparison kit, use Python 3.11 and a fresh output folder. Replace KP with D5 for flare days or D6 for radio flux.

~~~sh
python -m pip install numpy==2.2.6
python experiments/certify/run.py demo KP --out trial-kp
~~~

Read `trial-kp/report/summary.csv` for the margins and `trial-kp/report/witnesses.json` for the files and alerts. Run `python experiments/certify/shared/verify.py` to check the 240 published Kp minima.

## Get a score offline

Extract the starter, or clone this repository. In the folder containing `spacewx/`, run this flare example with Python 3.11. It needs only the standard library and a fresh output folder.

~~~sh
python -m spacewx demo D5 --out trial
~~~

Open **trial/scores/scores.csv**. Lower Brier loss is better. The 4,840 forecasts concern 605 target days. Compare rows with the same period, timing rule and label source.

## Datasets

| Tasks | Forecast | Data for new scores |
|---|---|---|
| [D1](experiments/support/examples/notebooks/D1.ipynb) · [D2](experiments/support/examples/notebooks/D2.ipynb) · [D3](experiments/support/examples/notebooks/D3.ipynb) | Wind magnetic field, Dst, cross-spacecraft wind speed | [Matching local editions](docs/DATASETS.md#verify-local-editions) for formal scores. [Practice offline](START.md#local-scalar-training). |
| [D4](experiments/support/examples/notebooks/D4.ipynb) · [D5](experiments/support/examples/notebooks/D5.ipynb) · [D6](experiments/support/examples/notebooks/D6.ipynb) | Three-hour Kp, X1+ flare peak day, F10.7 radio flux | Derived records included |
| [KP](experiments/support/examples/notebooks/KP.ipynb) | Combine a D2 classifier and D4 bulletins | Combiner inputs included |

[Train or submit a model](docs/DATASETS.md#use-a-model) · [Reference scores](docs/LEADERBOARD.md) · [Neural baselines and costs](experiments/neural/README.md) · [Python API](spacewx/README.md)

For bulletin models, [controlled training inputs](experiments/controls/README.md) screen two archive dates and isolate the clock flag. [Dst history controls](experiments/episodes/replication/README.md) evaluate the role of the last reading.

## Explore the evidence

- [Detection curves and warning costs](experiments/cost/README.md) show what changes as the outage budget grows.
- [Ranking and policy sensitivity](experiments/choice/README.md) documents the fixed-roster comparisons.
- [Other protocols and studies](experiments/README.md) use their own calendars and eligibility rules.

The [paper guide](paper/README.md) maps figures to data. The [study index](experiments/README.md) covers other comparisons. Keep restricted inputs local and follow [source terms](SOURCES.md). [Citation](CITATION.cff) · [Code licence](LICENSE) · [Contributing](.github/CONTRIBUTING.md)
