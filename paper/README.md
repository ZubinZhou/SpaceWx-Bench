# SpaceWx-Bench: Which Forecast Comparisons Survive Shared Bulletin Outages?

[English manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Offline comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/2d14c233ab4972dec92380f1515b9b144d4c6cbb/kits/SpaceWx-Bench-Compare.zip) · [Input provenance](../SOURCES.md)

SpaceWx-Bench tests forecast comparisons when services share versioned inputs. Two services can agree on every intact call and still [exchange ranks on utility](../experiments/certify/options/README.md) when they use different backups. Shared outages certify 17 of 30 strict Kp detection leads, versus eight from separate ranges. A simpler span bound finds all 17.

**Which decision changes?** [Intact Top-K](../experiments/certify/rosters/README.md) misses every winner on some allowed outage in 11 of 48 historical settings. Ten occur at the 1% validation alarm cap and none at the default 5%. In the [later-window test](../experiments/certify/replay/README.md), both rules retain the same services.

**Try a model.** Use [one CSV interface](../experiments/certify/README.md#bring-a-model) for Kp warnings, flare days and radio flux. The broader [task cards](../docs/DATASETS.md) cover six development tasks and the linked Kp forecast. D1–D3 require matching provider files. [Input access and reuse](../SOURCES.md) depend on the provider.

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
| Figure 2 | [Matched backups](../experiments/certify/options/tables/kp/backup_pairs.csv), use U and H with entry minus other |
| Table 2 and Figure 3 | pairs.csv, overview.csv and [method_summary.csv](../experiments/certify/shared/method_summary.csv). Read the opposite direction as minus the upper endpoint |
| Table 3 | Intact hits and false coverage in pairs.csv, maximum regret in candidates.csv |
| Table 4 | pairs.csv for the default, sensitivity.csv for the three alternatives |
| Table 5 | [factorial.csv](../experiments/certify/shared/factorial.csv), chain=1 for U and Uplus. Divide utility margins by 48 for hit units |
| Figure 4 | [endpoints.csv](../experiments/certify/shared/endpoints.csv) and [prior_regions.csv](../experiments/certify/shared/prior_regions.csv) |
| Sections 6 and 7 | [Warning settings](../experiments/certify/options/tables/grid/gates.csv), [rosters](../experiments/certify/options/tables/grid/rosters.csv) and [D6](../experiments/certify/options/tables/d6/summary.csv) |
| Table 6 | [Top-K loss](../experiments/certify/rosters/tables/summary.csv), [witness lists](../experiments/certify/rosters/tables/cells.csv) and [thresholds](../experiments/certify/rosters/tables/validation.csv) |
| Section 7 and Table 7 | [Backup policies](../experiments/certify/replay/tables/mechanism.csv), [April alert](../experiments/certify/replay/tables/trace.csv), [omissions](../experiments/certify/replay/tables/omissions.csv) and [transfer versus Top-K](../experiments/certify/replay/tables/transfer.csv) |
| Table 8 | timing.csv. Sum windows by task. Seconds depend on the machine |
| Other checks | omissions.csv, events.csv and daily.csv document group deletions, detection changes and first losses |

The [input guide](../experiments/certify/README.md) explains how to submit two new services. The [analysis plan](../experiments/certify/PLAN.md) describes prior exposure to these archives. Figure sources are in the Overleaf ZIP. The manuscript lists Zhibin Zhou, Yanjie Fu, Yunlong Li and Ziming Zou (corresponding author). Email addresses are omitted. The [layout report](layout.json) and [checker](check_review_pdf.py) flag contact details for manual review. They do not certify authorship or scientific claims.

## Additional protocols

The [technical guide](Protocols.pdf) and [source](Protocols.zip) use their own numbering for the six tasks and paired studies. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [verification examples](../experiments/checks/README.md), [weight explorer](Weights.html), [outage explorer](Outages.html) and [platform records](platforms.json) belong to those protocols. Compare rankings only on matching calendars.
