# SpaceWx-Bench: Which Forecast Comparisons Survive Shared Bulletin Outages?

[English manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Offline comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/155d1d998be19b6949f48389cb75f6aa0573716b/kits/SpaceWx-Bench-Compare.zip) · [Input provenance](../SOURCES.md)

Which differences in timely detections survive every allowed interruption? The exact Kp comparison adds six strict orderings in 2025 without removing a candidate. In 2026 it removes Tree and MLP. The result depends on the event definition. The [complete table](../experiments/certify/tables/overview.csv) includes both windows, flare days and radio flux.

## Locate the evidence

The [pinned analysis](https://github.com/zubin-zhou/SpaceWx-Bench/tree/155d1d998be19b6949f48389cb75f6aa0573716b/experiments/certify) uses the two-run calendar in the manuscript. From the root of the repository or extracted comparison kit, use Python 3.11 and NumPy 2.2.6.

~~~sh
python experiments/certify/verify.py
python experiments/certify/checks.py
python experiments/certify/reproduce.py rebuilt
~~~

| Manuscript | Files in [rebuilt](../experiments/certify/tables) |
|---|---|
| Figure 1 and Table 1 | Illustrative call graph and pairs.csv, one calendar per panel |
| Table 2 and Figure 2 | pairs.csv and overview.csv. Read the opposite direction as minus the upper endpoint |
| Table 3 | Intact hits and false coverage in pairs.csv, maximum regret in candidates.csv |
| Figure 3 | budgets.csv and crossings.csv. Use exact for each integer cap |
| Table 4 | timing.csv. Sum windows by task. Seconds depend on the machine |
| Table 5 | pairs.csv for the default, sensitivity.csv for the three alternatives |
| Table 6 | utility.csv, with scores in units of 1/48, and candidates.csv |
| Other checks | omissions.csv, events.csv and daily.csv document group deletions, detection changes and first losses |

The [input guide](../experiments/certify/README.md) explains how to submit two new services. The [analysis plan](../experiments/certify/PLAN.md) describes prior exposure to these archives. Figure sources are in the Overleaf ZIP. The review preview has a pending byline. The [layout report](layout.json) and [checker](check_review_pdf.py) flag that pending step. They do not certify authorship or scientific claims.

## Additional protocols

The [technical guide](Protocols.pdf) and [source](Protocols.zip) use their own numbering for the six tasks and paired studies. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [verification examples](../experiments/checks/README.md), [weight explorer](Weights.html), [outage explorer](Outages.html) and [platform records](platforms.json) belong to those protocols. Compare rankings only on matching calendars.
