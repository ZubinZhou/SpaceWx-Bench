# SpaceWx-Bench: Stable Rankings Can Hide Missed Warnings

[Review PDF](SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable LaTeX](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Reproduction kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Choice.zip) · [Download the interactive replay](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/paper/Choice.html) · [Source terms](CREDIT.txt)

Two missing bulletin files in 2025 and four in 2026 can each erase two timely detections by Linear, the validation choice. Every Brier rank stays fixed within each of five rosters. Linear makes the same false alerts at each lead, down to the individual three-hour target. These examples use historical data and simulated losses. We lack records of actual receipt or operator action.

**Verify the two minima offline.** In the [small warning kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/main/kits/SpaceWx-Bench-Warnings.zip), run `python audit.py`. It checks both minima and their uniqueness using only the Python standard library. In the checkout use `python -IBS paper/explorer/audit.py`.

Download **Choice.html** and open it locally, or extract the whole kit. See [how to build the page](explorer/README.md). From `experiments/development/ridge` run `python witness.py` for the two cases. See [replication steps and dependencies](../REPRODUCE.md). The preview has eight content pages, references on page 9, and Appendices A–F on pages 10–18. Author information awaits confirmation. The [layout report](layout.json) and [layout checker](check_review_pdf.py) cover the preview.

## Locate the evidence

The six primary services share the fallback probability, lead-specific training rows and target schedule. The study's [time ledger](../experiments/choice/data/clocks.csv), [validation seal](../experiments/choice/results/seal.json) and [guide to units](../experiments/choice/README.md#read-the-evidence) define the comparisons. One missing list applies to all services and both leads.

| Paper item | Underlying evidence |
|---|---|
| Figure 1 · timely detections with first place unchanged | [Replay](../experiments/choice/results/replay.csv) and [event detail](../experiments/choice/results/event_detail.csv) |
| Table 1 · six tasks | [Task cards](../docs/DATASETS.md) and [fold manifest](../experiments/development/manifest.csv) |
| Table 2 and Figure 2 · which services can win | [All margins and counts](../experiments/choice/results/front.csv) and [validation choices](../experiments/choice/results/transfer.csv) |
| Section 6.1 and Appendix F · all ranks and false alerts unchanged | [Five rosters](../experiments/development/ridge/README.md), [bounds](../experiments/development/ridge/results/order.csv), [shortest lists](../experiments/development/ridge/results/short.csv), [per-lead audit](../experiments/development/ridge/results/witness.csv) |
| Table 3 · files needed for protection | [Minimum sets](../experiments/choice/results/protection.csv) and [disjoint certificates](../experiments/choice/results/disjoint.json) |
| Figure 3 · alternative archive copies | [Events](../experiments/choice/results/changed_events.csv) and [aggregate effects](../experiments/choice/results/recovery.csv) |
| Figure 4 · transferring the alarm budget | [Selection](../experiments/choice/results/alarm_transfer.csv) and [composition](../experiments/choice/results/composition.csv) |
| Table 4 · same targets, different fit or cutoff | [Intact results](../experiments/choice/results/constant_actions.csv) and [fresh_threshold / held_threshold](../experiments/choice/results/control_models.csv) |
| Figure 5 · comparison with a numerical bulletin | [Plan](../experiments/choice/OPERATING.md), [paired differences](../experiments/choice/results/operating.csv) and [extra interruptions](../experiments/choice/results/runs.csv) |
| Tables 5–8 · schedules, searches and policies | [Coverage](../experiments/choice/bank/coverage.csv), [scan sizes](../experiments/choice/results/scan_cost.csv), [cutoffs](../experiments/choice/results/alarms.csv), [price](../experiments/choice/results/trade.csv), [controls](../experiments/choice/results/control_trade.csv), [fallback](../experiments/choice/results/branch_trade.csv), [seventh service](../experiments/choice/results/seventh_trade.csv) |
| Tables 9–11 · transfer and sensitivity | [Alarm policies](../experiments/choice/results/alarm_transfer.csv), [rosters and clocks](../experiments/choice/results/front.csv), [interruptions](../experiments/choice/results/runs.csv) |
| Tables 12–13 · reuse and additional competitors | [Development splits](../experiments/development/manifest.csv), [crosswalk](../experiments/development/crosswalk.csv), [additional entries](../experiments/development/ridge/results/summary.csv) and [complete order](../experiments/development/ridge/results/order.csv) |

## Task protocols and verification examples

The [technical guide](Protocols.pdf) and its [LaTeX source](Protocols.zip) retain the original numbering for six tasks, observation studies and pairwise comparisons. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [additional checks](../experiments/checks/README.md), [weight explorer](Weights.html), [pairwise outage explorer](Outages.html) and [earlier platform records](platforms.json) belong to these protocols. The current choice study has a separate [cross-platform fit check](../experiments/choice/results/platform.csv). Earlier and current fits use different calendars. Do not merge their rankings.
