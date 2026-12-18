# SpaceWx-Bench: Which Forecast Comparisons Survive Shared Bulletin Outages?

[English manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Offline comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/8f422afa16bf7a5c723c61e034af7f6e9ac5117a/kits/SpaceWx-Bench-Compare.zip) · [Input provenance](../SOURCES.md)

A shared outage changes the comparison even when each service is scored correctly in isolation. On the default Kp task, separate extrema certify 8 strict leads and common outages certify 17. The [span and segment bounds](../experiments/certify/shared/README.md) separate the contribution of file identity from solver choice. At 48 false-alert hours per hit, the [shortlist](../experiments/certify/shared/gates.csv) shrinks in both windows. The only new exclusion in 2025 has six hours of margin.

## Locate the evidence

The [pinned analysis](https://github.com/zubin-zhou/SpaceWx-Bench/tree/8f422afa16bf7a5c723c61e034af7f6e9ac5117a/experiments/certify) uses the two-run calendar in the manuscript. From the root of the repository or extracted comparison kit, use Python 3.11 and NumPy 2.2.6.

~~~sh
python experiments/certify/shared/verify.py
python experiments/certify/verify.py
python experiments/certify/checks.py
python experiments/certify/reproduce.py rebuilt
~~~

| Manuscript | [Base tables](../experiments/certify/tables) and [shared controls](../experiments/certify/shared) |
|---|---|
| Figure 1 and Table 1 | Illustrative call graph and pairs.csv, one calendar per panel |
| Table 2 and Figure 2 | pairs.csv, overview.csv and [method_summary.csv](../experiments/certify/shared/method_summary.csv). Read the opposite direction as minus the upper endpoint |
| Table 3 | Intact hits and false coverage in pairs.csv, maximum regret in candidates.csv |
| Figure 3 | budgets.csv and crossings.csv. Use exact for each integer cap |
| Table 4 | timing.csv. Sum windows by task. Seconds depend on the machine |
| Table 5 | pairs.csv for the default, sensitivity.csv for the three alternatives |
| Table 6 | [factorial.csv](../experiments/certify/shared/factorial.csv), chain=1 for U and Uplus. Divide utility margins by 48 for hit units |
| Trade-off intervals | [endpoints.csv](../experiments/certify/shared/endpoints.csv) and [prior_regions.csv](../experiments/certify/shared/prior_regions.csv) |
| Other checks | omissions.csv, events.csv and daily.csv document group deletions, detection changes and first losses |

The [input guide](../experiments/certify/README.md) explains how to submit two new services. The [analysis plan](../experiments/certify/PLAN.md) describes prior exposure to these archives. Figure sources are in the Overleaf ZIP. The review preview has a pending byline. The [layout report](layout.json) and [checker](check_review_pdf.py) flag that pending step. They do not certify authorship or scientific claims.

## Additional protocols

The [technical guide](Protocols.pdf) and [source](Protocols.zip) use their own numbering for the six tasks and paired studies. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [verification examples](../experiments/checks/README.md), [weight explorer](Weights.html), [outage explorer](Outages.html) and [platform records](platforms.json) belong to those protocols. Compare rankings only on matching calendars.
