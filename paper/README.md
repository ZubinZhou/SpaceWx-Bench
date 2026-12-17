# SpaceWx-Bench: Stable Rankings Can Hide Missed Warnings

[Manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [LaTeX source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Reproduction kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Choice.zip) · [Offline replay](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Choice.html) · [Credits](CREDIT.txt)

**Try the central comparison.** On the 2026 panel, select Linear and remove files `37 208 209 210`. Then use `100 101 264 265`. Both lists keep all Brier ranks in the five rosters and all of Linear's false alerts. The first maximizes Linear's Brier loss with four files missing under those constraints. Only the second costs two timely detections.

The [explorer](explorer/README.md) uses the primary event rule. The [boundary check](../experiments/boundary/README.md) compares four rules, tests fallback choices and returns event IDs. For the fast minimum-length check, extract the [small warning kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Warnings.zip) and run `python audit.py`. See [all commands and dependencies](../REPRODUCE.md).

## Locate the evidence

| Paper item | Underlying evidence |
|---|---|
| Figure 1 · why 48 h can mean 45 h of notice | [Changed forecasts](../experiments/choice/results/changed_events.csv) and [archive comparison](../experiments/choice/results/recovery.csv) |
| Table 1 · six schedules | [Task cards](../docs/DATASETS.md) and [development splits](../experiments/development/manifest.csv) |
| Sections 3–4 · inputs and choices | [Time ledger](../experiments/choice/data/clocks.csv), [validation record](../experiments/choice/results/seal.json) and [model definitions](../experiments/choice/README.md) |
| Figure 2 and Tables 2–3 · score, fallback and event rules | [Results and event IDs](../experiments/boundary/results.json), [output guide](../experiments/boundary/README.md), [shortest lists](../experiments/development/ridge/results/short.csv) and [direct audit](explorer/audit.py) |
| Table 4 · six services | [Intact scores and ranks](../experiments/choice/results/front.csv), [timely warnings](../experiments/choice/results/alarms.csv), [event limits](../experiments/choice/results/event_limits.csv) and [paired intervals](../experiments/choice/results/intervals.csv) |
| Section 6 · additional candidates and clocks | [Rosters](../experiments/development/ridge/results/summary.csv), [intact choices](../experiments/choice/results/transfer.csv) and [archive gaps](../experiments/choice/results/archives.csv) |
| Table 5 · updating Linear | [Control fits](../experiments/choice/results/control_models.csv), [constant actions](../experiments/choice/results/constant_actions.csv) and [paired events](../experiments/choice/results/event_detail.csv) |
| Figure 3 · direct bulletin threshold | [Protocol](../experiments/choice/OPERATING.md), [differences](../experiments/choice/results/operating.csv) and [run limits](../experiments/choice/results/runs.csv) |
| Appendices A–C and Table 6 | [Coverage](../experiments/choice/bank/coverage.csv), [scan costs](../experiments/choice/results/scan_cost.csv), [refit sensitivity](../experiments/choice/results/platform.csv) and [entrant interface](../experiments/choice/README.md#add-one-service-with-a-csv) |

The preview has seven content pages, references on page 8 and appendices on pages 9–11. Author details await confirmation. [Layout report](layout.json) · [Layout checker](check_review_pdf.py)

## Additional protocols

The [technical guide](Protocols.pdf) and [source](Protocols.zip) use their own numbering for the six tasks and paired studies. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [verification examples](../experiments/checks/README.md), [weight explorer](Weights.html), [outage explorer](Outages.html) and [platform records](platforms.json) belong to those protocols. Compare rankings only on matching calendars.
