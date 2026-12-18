# SpaceWx-Bench: When Are Forecast Rankings Reliable under Shared Input Outages?

[English manuscript](SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Offline comparison kit](https://raw.githubusercontent.com/zubin-zhou/SpaceWx-Bench/d6b0db219040dc9766d6ecd66d0964bf64b79ee3/kits/SpaceWx-Bench-Compare.zip) · [Input provenance](../SOURCES.md)

The paper asks which service leads on every legal outage, how that conclusion changes with the event definition and whether it helps to choose models in advance. The same file state applies to every use. Kp combines both leads before counting timely hits. A positive worst paired difference establishes a strict lead.

## Locate the evidence

[Fixed analysis snapshot](https://github.com/zubin-zhou/SpaceWx-Bench/tree/d6b0db219040dc9766d6ecd66d0964bf64b79ee3) · [New model interface](../experiments/certify/README.md#bring-a-model) · [Full reproduction](../REPRODUCE.md)

| In the paper | Source and check |
|---|---|
| Figure 1 | [April warning](../experiments/certify/replay/tables/trace.csv) with and without an eligible backup |
| Figure 2 | [Intact ties](../experiments/certify/options/tables/kp/backup_pairs.csv) and signed margins under shared lists |
| Figure 3 | [Outage shapes](../experiments/reliability/tables/kp1/summary.csv), any credit, budget rows with file caps 33 and 27 |
| Figure 4 | [Signed hit differences](../experiments/reliability/tables/audit1/states.csv) for Base (fallback) against Hinge and Tree, 2025, continuous-any-5 and quiet24-any-5 |
| Table 1 | [Version export](../experiments/certify/options/README.md) and [coverage check](../experiments/reliability/validate.py). The development splits have their own calendars. |
| Table 2 | [Roster sizes and leads](../experiments/reliability/tables/model1/rosters.csv), continuous-any-5, H. Count names in the last two columns. |
| Table 3 | [Seed-zero Brier](../experiments/reliability/tables/model1/brier.csv), [intact alerts](../experiments/reliability/tables/model1/alerts.csv), [paired intervals](../experiments/reliability/tables/model1/intervals.csv) |
| Table 4 | [Fixed earlier lists](../experiments/reliability/tables/audit1/transfer.csv), [differences in maximum loss](../experiments/reliability/tables/audit1/delta.csv) and [per-scenario losses](../experiments/reliability/tables/audit1/cases.csv) |
| Table 5 | [External counts](../experiments/reliability/tables/summary/cross_counts.csv), 5%, two runs, [refit and coverage](../experiments/reliability/README.md) |
| Appendices A–B | [Development splits](../experiments/development/manifest.csv), [model specification](../experiments/reliability/models/train.py), [bounds and validation](../experiments/certify/shared/README.md) |
| Appendices C–E | [Event and regret checks](../experiments/certify/tables), [equal-size lists](../experiments/certify/rosters/README.md), [shift-based selection](../experiments/certify/replay/README.md), [radio comparisons](../experiments/certify/options/README.md) |

Run from the full checkout with Python 3.11 and NumPy 2.2.6 in a fresh output directory.

~~~sh
python experiments/reliability/replay.py trial-reliability
~~~

This uses archived Kp predictions and external pair tables. See [refit instructions](../experiments/reliability/README.md) for the optional provider inputs. Only the original comparison commands below also work from the smaller offline comparison kit.

~~~sh
python experiments/certify/shared/verify.py
python experiments/certify/rosters/run.py shortlist-check
python experiments/certify/replay/run.py archive-check
python experiments/certify/options/reproduce.py all trial-all
python experiments/certify/verify.py
python experiments/certify/checks.py
python experiments/certify/reproduce.py rebuilt
~~~

## Typesetting and reuse

The source ZIP includes the ACM class, bibliography, vector figures and drawing code. Use pdfLaTeX, BibTeX and two more pdfLaTeX runs. Main text including disclosures ends on page 8. References occupy page 9 and appendices A–E occupy pages 10–15. The [layout check](check_review_pdf.py) uses PyMuPDF and returns status 2 for the [preview](layout.json) because contact details are omitted. The draft is unsubmitted.

## Additional protocols

The [technical guide](Protocols.pdf) and [source](Protocols.zip) use their own numbering for the six tasks and paired studies. The command `python -m spacewx paper` reproduces that guide's paired example. The [paired study](../experiments/pairs/README.md), [verification examples](../experiments/checks/README.md), [weight explorer](Weights.html), [outage explorer](Outages.html) and [platform records](platforms.json) belong to those protocols. Compare rankings only on matching calendars.
