# SpaceWx-Bench

[Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf](paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Get the offline starter](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Start.zip) · [Task registry](docs/TASKS.md) · [Data terms](SOURCES.md)

**Would the same model give the same warning score if the archive changed?** SpaceWx-Bench links observations, available bulletin editions and verification labels across seven space weather tasks. Its 67,028 scheduled test calls include repeated targets and unverified outcomes. For three tasks, 17,516 decision keys link to 33,935 input options, including backups.

In 2024 one rule detected 9 of 36 geomagnetic events with one archive and 15 with another. Restricting both to the same available bulletin slots gave 9 hits and 498 false hours in both. [Replay the comparison](experiments/atlas/README.md) or [compare the records with other benchmarks](experiments/value/COMPARISON.md).

![How one report supplies two decisions](paper/atlas.png)

## Start here

**No Python needed to explore the results.** Extract the starter and open **Explore.html**, or save [the standalone viewer](Explore.html) locally. Try Tree and Variable in 2025. Switch from counting hits to crediting each hit with 48 hours of false alarms. The two services exchange places. [Inspect the calculation](experiments/findings/README.md).



Four development tasks and three service evaluations run offline after setup. Extract the [pinned starter](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/2ef6385e15325d8a9d5cda5ab8ccbbd6d4d928ec/kits/SpaceWx-Bench-Start.zip) or use this checkout with Python 3.11 and NumPy 2.2.6. Run from the directory containing start.py. Choose a fresh output path.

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
| D4 Kp bulletin updates | Brier by cycle, clock and label | — |
| D5 Flare outlooks | Daily X1+ probability | R2 merges three updates and uses matched training rows |
| D6 F10.7 | MAE at 21, 45 and 69 h | R3 keeps complete issues |
| D7 Combined Kp | Brier at 24 and 48 h | R1 pairs leads and counts one hit per event |

The [join table](experiments/resource/bridge.csv) maps each development decision to its test option count. R1–R3 correspond to stored codes T1–T3. D7 uses KP in the development CLI. The legacy all and matrix commands retain the wider D5 training fit.

## What changes a comparison?

Choosing the last Kp update for each target without checking the issue time admits future versions on 7,841 of 9,648 R1 calls. It reverses three of twelve Brier comparisons in a four-service check. No timely-hit comparison reverses. The Brier reversals depend on the sampled dates. Requiring archive modification as well as issue eligibility changes no selected file in these two windows. [Version audit and limits](experiments/value/README.md#what-the-version-experiment-measures)

A 24-hour lead to a disturbed bin can still leave only three hours before onset. In 2025 MLP had four more timely hits than Hinge and 39 additional false hours. On shared file losses the difference in hits ranges from one to five.

A report can supply both the latest measurement and a later lag. On R3 we compared row deletion with tracking all uses of the same reports across seven services. Under two specified runs of 24 and 25 missing files, the winner changes in 10,715 of 287,840 placements. Across the full stress budget the same 14 of 21 pairs remain strict. [Replay evidence](experiments/findings/links.csv)

![Matching two archives and tracing missing reports](paper/backup.png)

## Comparing models and histories

[Full model matrix](experiments/findings/matrix.csv) · [Paired intervals](experiments/findings/contrasts.csv) · [Rebuild the analyses](experiments/findings/code/README.md)

DLinear improves on persistence in the Solar Orbiter to Parker Solar Probe direction. The reverse comparison has a wider interval around zero. Frozen TimesFM 2.5 has higher error than history ridge on six of seven continuous panels. On D6 a 27-day linear model improves over a two-measurement ridge in two windows. Its advantage shrinks when ridge also gets longer histories.

![Directional transfer and solar flux history](paper/inputs.png)

On R2 the MLP has higher Brier loss than the bulletin on X1+ days and lower loss on other days. This split recurs on 39 event days in 2024 and 22 across the main windows. The earlier period was previously used for calibration. [Training and coverage checks](experiments/atlas/models/README.md)

On 981 complete R3 issues, an issued forecast reduces ridge MAE by 0.367 sfu with two observations and by 0.025 with 27 days of history. In a separate 331-issue window, the 95% interval for the difference in gains includes zero. [Inspect the temporal replication](experiments/atlas/models/flux.csv). The shared-loss test applies to the short history only.

## Which rankings hold?

For R1, 28 of 110 hit comparisons stay strict across the default interruptions. None retains the original direction in 95% of 999 resamples of 27-day blocks. Removing unmatched bulletin slots on their actual dates reverses only one hit comparison. Those slots describe archive differences. No receiver logs are available to estimate outage frequencies.

Holding the validation false-alert count fixed while changing the lead allocation preserves 12 of the 28 comparisons under all three settings. At 48 false hours per hit, 18 agree with hit order, nine become unresolved and one reverses. [Matched comparisons](experiments/findings/matched.csv) · [False alarm tradeoffs](experiments/findings/costs.csv)

![Strict comparisons under file loss and date resampling](paper/flare.png)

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
