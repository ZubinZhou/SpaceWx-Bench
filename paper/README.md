# SpaceWx-Bench: Stable Rankings Can Hide Missed Warnings

[Manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [LaTeX source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Reproduction kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Choice.zip) · [Offline replay](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Choice.html) · [Credits](CREDIT.txt)

**Try the central comparison.** On the 2026 panel, select Linear and remove files `37 208 209 210`. Then use `100 101 264 265`. Both lists keep all Brier ranks in the five rosters and all of Linear's false alerts. The first maximizes Linear's Brier loss with four files missing under those constraints. Only the second costs two timely detections.

[Submit a new model](../experiments/choice/README.md#add-one-service-with-a-csv) · [Inspect the bilingual report](../experiments/boundary/README.md#read-a-joint-report) · [Compare services on the same lists](../experiments/boundary/tables/paired.json)

The [explorer](explorer/README.md) uses the primary event rule. The [boundary check](../experiments/boundary/README.md) compares four rules, tests fallback choices and returns event IDs. For the fast minimum-length check, extract the [small warning kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Warnings.zip) and run `python audit.py`. See [all commands and dependencies](../REPRODUCE.md).

## Locate the evidence

| Paper item | Underlying evidence |
|---|---|
| Figure 1 · why 48 h can mean 45 h of notice | [Changed forecasts](../experiments/choice/results/changed_events.csv) and [archive comparison](../experiments/choice/results/recovery.csv) |
| Table 1 · six schedules | [Task cards](../docs/DATASETS.md) and [development splits](../experiments/development/manifest.csv) |
| Sections 3–4 · inputs and choices | [Time ledger](../experiments/choice/data/clocks.csv), [validation record](../experiments/choice/results/seal.json) and [model definitions](../experiments/choice/README.md) |
| Figure 2 and Tables 2–3 · score, fallback and event rules | [Results and event IDs](../experiments/boundary/results.json), [output guide](../experiments/boundary/README.md), [shortest lists](../experiments/development/ridge/results/short.csv) and [direct audit](explorer/audit.py) |
| Table 4 · intact scores and maximum loss | [Scores](../experiments/choice/results/control_models.csv) · [bound by service](../experiments/boundary/tables/comparison.csv) · [examples](../experiments/boundary/tables/examples.json) |
| Section 6 · additional candidates and clocks | [Rosters](../experiments/development/ridge/results/summary.csv), [intact choices](../experiments/choice/results/transfer.csv) and [archive gaps](../experiments/choice/results/archives.csv) |
| Table 5 · absolute detections after updating | [Intact counts](../experiments/choice/results/control_models.csv) · [remaining detections](../experiments/boundary/tables/comparison.csv) · [local constraints](../experiments/boundary/tables/local.json) |
| Figure 3 · four policies on the same seven missing files | [Shared lists](../experiments/boundary/tables/paired.json) under policies, cases, no_new_ids · [rebuild](../experiments/boundary/README.md#rebuild-the-cross-model-and-update-study) |
| Sections 6–7 · conditional comparison and cost | [Direct rule](../experiments/choice/OPERATING.md) · [Brier screening](../experiments/boundary/tables/screen.csv) · [timings](../experiments/boundary/tables/timing.csv) |
| Table 6 · public comparison | [Scorer](../experiments/fair/README.md) · [frozen choices](../experiments/fair/tables/decision/selection.json) · [scores](../experiments/fair/tables/decision/scores.csv) · [paired differences](../experiments/fair/tables/decision/contrasts.csv) |
| Section 7 · diagnostics | [Group exclusions](../experiments/fair/tables/cross/leave_group.csv) · [threshold drift](../experiments/fair/tables/drift/availability.csv) · [screening](../experiments/fair/tables/short/screen.csv) |
| Table 7 and Figure 4 · Kp and flare days | [D5 forecasts](../experiments/fair/tables/cross/scores.csv) · [counts](../experiments/fair/tables/cross/frequency.csv) · [2025 restoration](../experiments/fair/tables/cross/shared-2025.json) · [2026 counterexample](../experiments/fair/tables/cross/shared-2026.json) |
| Appendices A–C and Table 8 | [Coverage](../experiments/choice/bank/coverage.csv), [scan costs](../experiments/choice/results/scan_cost.csv), [refit sensitivity](../experiments/choice/results/platform.csv) and [entrant interface](../experiments/choice/README.md#add-one-service-with-a-csv) |

The preview has eight content pages, references on page 9 and appendices on pages 10–12. Author details await confirmation. [Layout report](layout.json) · [Layout checker](check_review_pdf.py)

## Additional protocols

The [technical guide](Protocols.pdf) and [source](Protocols.zip) use their own numbering for the six tasks and paired studies. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [verification examples](../experiments/checks/README.md), [weight explorer](Weights.html), [outage explorer](Outages.html) and [platform records](platforms.json) belong to those protocols. Compare rankings only on matching calendars.
