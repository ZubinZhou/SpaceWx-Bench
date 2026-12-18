# SpaceWx-Bench: Forecast Reliability Under Shared Outages

[Supplementary comparison](../experiments/certify/RESULTS.md) · [Reproduce the bounds and candidate lists](../experiments/certify/README.md#reference-results). The exact comparison narrows the Kp shortlist in the partial 2026 window only. The PDF predates these supplementary tables.

**Archive check.** Of two 2025 event pairs restored by a common file in the printed-time simulation, one survives training-copy screening. The 7 November example remains. [Controlled D5 replay](../experiments/controls/days.json) · [Methods](../experiments/controls/README.md)

[Manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [LaTeX source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Reproduction kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Choice.zip) · [Offline replay](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Choice.html) · [Credits](CREDIT.txt)

**Start with a shared interruption.** Run `python experiments/cost/profiles.py KP --out storms` and open `storms/index.html`. Compare the same files under two objectives. On a 2026 list Linear detects 11 events against nine for Base, yet misses all four events peaking at Kp seven or higher. Base detects two. [Use your forecasts](../experiments/cost/README.md#compare-your-forecasts) or [reproduce the paper](../REPRODUCE.md).

The [offline replay](Choice.html) covers the separate ranking audit. On the 2026 panel, select Linear and compare `37 208 209 210` with `100 101 264 265`. Both keep all five rankings and every false alert unchanged. Only the second loses two detections. [Check other event rules](../experiments/boundary/README.md) · [Explore individual decisions](explorer/README.md)

## Locate the evidence

| Paper item | Underlying evidence |
|---|---|
| Figure 1 and Table 1 · the forecast calendar | [Task cards](../docs/DATASETS.md), [development scores](../docs/LEADERBOARD.md), [clocks](../experiments/choice/data/clocks.csv) and [model definitions](../experiments/choice/README.md) |
| Figure 2 and Table 2 · public comparison | [Response curves](../experiments/cost/tables/curves.csv), [paired limits](../experiments/cost/tables/pairs.csv) and [validation choices](../experiments/cost/tables/selection.csv) |
| Tables 3–4 · common outages and observed peaks | [Cost thresholds](../experiments/cost/tables/cost.csv), [replays](../experiments/cost/tables/crossplay.csv), [peak bands](../experiments/cost/tables/severity.csv) and [random draws](../experiments/cost/tables/sample.csv) |
| Table 5 · training and update | [Fits](../experiments/cost/tables/training.csv), [event checks](../experiments/cost/tables/identity.csv), [historical update](../experiments/cost/tables/updated.csv), [groups](../experiments/cost/tables/groups.csv) and [time](../experiments/cost/tables/timing.csv) |
| Figure 3 and Table 6 · conditional audit | [Constraints and witnesses](../experiments/boundary/results.json) and [loss-based screening](../experiments/fair/tables/short/screen.csv) |
| Figure 4 and Table 7 · flare days | [File restoration](../experiments/fair/tables/cross/shared-2025.json), [first losses](../experiments/cost/tables/first.csv) and [response curves](../experiments/cost/tables/days.csv) |
| Section 7.2 · radio flux | [Separate source and continuous score](../experiments/cost/tables/radio.csv) |
| Appendices A–C and Table 8 | [Coverage](../experiments/choice/bank/coverage.csv), [scan costs](../experiments/choice/results/scan_cost.csv), [refit sensitivity](../experiments/choice/results/platform.csv) and [entrant interface](../experiments/choice/README.md#add-one-service-with-a-csv) |

The preview has eight content pages, references on page 9 and appendices on pages 10–12. Author details await confirmation. [Layout report](layout.json) · [Layout checker](check_review_pdf.py)

## Additional protocols

The [technical guide](Protocols.pdf) and [source](Protocols.zip) use their own numbering for the six tasks and paired studies. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [verification examples](../experiments/checks/README.md), [weight explorer](Weights.html), [outage explorer](Outages.html) and [platform records](platforms.json) belong to those protocols. Compare rankings only on matching calendars.
