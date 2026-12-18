# SpaceWx-Bench: Which Forecast Comparisons Survive Shared Bulletin Outages?

[English manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Offline comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/2d14c233ab4972dec92380f1515b9b144d4c6cbb/kits/SpaceWx-Bench-Compare.zip) · [Input provenance](../SOURCES.md)

Two services can agree on every intact forecast and still exchange ranks on warning utility under [common outages](../experiments/certify/options/README.md). Separate extrema certify 8 strict Kp detection leads and shared outages certify 17. At 48 false-alert hours per timely hit the shortlist shrinks in both windows for 10 of 24 settings. For radio flux the simpler lead bound recovers the same candidates as the full comparison in every tested window.

In the [same-window comparison](../experiments/certify/rosters/README.md), the intact leaders miss all winners on a feasible outage in 11 of 48 cells, including zero at the default alarm cap. In a separate [retrospective replay](../experiments/certify/replay/README.md), a backup changes which service can be excluded. Under either timing rule the 2025 shared roster matches the same number of intact leaders. The replay provides no extra selection gain.

## Locate the evidence

The [pinned analysis](https://github.com/zubin-zhou/SpaceWx-Bench/tree/2d14c233ab4972dec92380f1515b9b144d4c6cbb/experiments/certify) uses the two-run calendar in the manuscript. From the root of the repository or extracted comparison kit, use Python 3.11 and NumPy 2.2.6.

~~~sh
python experiments/certify/shared/verify.py
python experiments/certify/rosters/run.py shortlist-check
python experiments/certify/replay/run.py archive-check
python experiments/certify/options/reproduce.py all trial-all
python experiments/certify/verify.py
python experiments/certify/checks.py
python experiments/certify/reproduce.py rebuilt
~~~

| Manuscript | [Base tables](../experiments/certify/tables) and [shared controls](../experiments/certify/shared) |
|---|---|
| Figure 1 and Table 1 | [April alert](../experiments/certify/replay/tables/trace.csv), [split counts](../experiments/development/manifest.csv) and [development results](../experiments/neural/results/scores.csv) |
| Table 2 and Figure 2 | pairs.csv, overview.csv and [method_summary.csv](../experiments/certify/shared/method_summary.csv). Read the opposite direction as minus the upper endpoint |
| Table 3 | Intact hits and false coverage in pairs.csv, maximum regret in candidates.csv |
| Figure 3 | [Matched backups](../experiments/certify/options/tables/kp/backup_pairs.csv), use U and H with entry minus other |
| Table 4 | timing.csv. Sum windows by task. Seconds depend on the machine |
| Table 5 | pairs.csv for the default, sensitivity.csv for the three alternatives |
| Table 6 | [factorial.csv](../experiments/certify/shared/factorial.csv), chain=1 for U and Uplus. Divide utility margins by 48 for hit units |
| Trade-off intervals | [endpoints.csv](../experiments/certify/shared/endpoints.csv) and [prior_regions.csv](../experiments/certify/shared/prior_regions.csv) |
| Sections 6 and 7 | [Warning settings](../experiments/certify/options/tables/grid/gates.csv), [rosters](../experiments/certify/options/tables/grid/rosters.csv) and [D6](../experiments/certify/options/tables/d6/summary.csv) |
| Table 7 | [Top-K loss](../experiments/certify/rosters/tables/summary.csv), [witness lists](../experiments/certify/rosters/tables/cells.csv) and [thresholds](../experiments/certify/rosters/tables/validation.csv) |
| Section 7 and Table 8 | [Backup policies](../experiments/certify/replay/tables/mechanism.csv), [April alert](../experiments/certify/replay/tables/trace.csv), [omissions](../experiments/certify/replay/tables/omissions.csv) and [transfer versus Top-K](../experiments/certify/replay/tables/transfer.csv) |
| Other checks | omissions.csv, events.csv and daily.csv document group deletions, detection changes and first losses |

The [input guide](../experiments/certify/README.md) explains how to submit two new services. The [analysis plan](../experiments/certify/PLAN.md) describes prior exposure to these archives. Figure sources are in the Overleaf ZIP. The review preview has a pending byline. The [layout report](layout.json) and [checker](check_review_pdf.py) flag that pending step. They do not certify authorship or scientific claims.

## Additional protocols

The [technical guide](Protocols.pdf) and [source](Protocols.zip) use their own numbering for the six tasks and paired studies. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [verification examples](../experiments/checks/README.md), [weight explorer](Weights.html), [outage explorer](Outages.html) and [platform records](platforms.json) belong to those protocols. Compare rankings only on matching calendars.
