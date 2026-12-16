# What Must a Forecast Archive Keep?

[Read the 8-page main paper and appendix](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/records/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Full offline kit, 84 MB](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/paper/SpaceWx-Bench-KDD.zip) · [Verify downloads](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/records/paper/SHA256SUMS) · [Trace a claim](EVIDENCE.md)

An evaluation can keep every worst-case score and still lose the answer to a simple question. **What would we have predicted if two particular reports had never arrived?** A forecast superseded today may be the one a service needs tomorrow.

## First try one decision

[Download this 29 KB example](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/paper/SpaceWx-Bench-Example.zip), extract it and open `Try.html` locally. Mark 6 and 7 April missing, then bring back 6 April. The page evaluates the same missing dates under two histories. No internet connection or Python is needed. The [worked numbers](EXAMPLE.md) explain which one value matters.

Or use a checkout of the main branch and CPython 3.11. From the repository root run

```sh
python -IBS reproduce/records/paper/try_archive.py --plan-only
python -IBS reproduce/records/paper/try_archive.py
```

1. **Before verification**, the first command reads two small files. It identifies the one extra prediction to keep beyond the newest two for that use. Try removing the truth file from a copy of the example. Planning still works.
2. **With verification**, the second tests all 8,192 missing sets. The recorded 5 April estimate saves 82 MW of absolute error for the specified pair. The constructed replacement costs 198 MW. The histories give the same worst score at each budget. Across the full sparse calendar the same edit changes mean savings by only 0.064 MW on those dates. Both means stay positive.

Read [the question we fixed](QUESTION.md) and [the results](worked.json). The observed forecast and alternate value are identified separately. The example was constructed after seeing the evidence. Neither service logs nor actual outage probabilities enter the calculation.

## Why not just remove two rows?

![Two predictions for the same target. Both delayed, with the first one back by the second deadline, saves 1 unit. When it stays lost, the same pair of missed deadlines costs 2 instead.](figures/two-days.png)

In Figure 1 the outcome is 0. The reference predicts 3 twice. With neither report use 4. If A is back in time to cover for B, the total absolute error is 4 + 1. If it stays lost, it is 4 + 4. Both rules agree on all single failures. [Run the two-decision example](../../../experiments/records/TOOL.md) or [read the exact conditions for deleting cases](BASELINE.md).

## Choose the test that fits the data

| What you have | What you can test | Start here |
|---|---|---|
| A dated table of paired errors | If a missing release only cancels its own saving and returns by the next decision, deleting its cases gives the same sign whenever any cases remain. The mean may differ. | [Derivation](BASELINE.md) and [18 overlapping schedules](deletion.json) |
| Forecasts that serve as backups | Which values could be needed again, which missing sets change a score and what a reduced record can still reproduce | [Planner](preserve.py), [instructions](ARCHIVE.md) and [CSV contract](../../../experiments/records/TOOL.md) |
| A model to compare on the solar panels | Issue predictions before seeing outcomes, preserve the original schedule and compare with fixed alternatives | [Prediction-only interface](../../../experiments/transfer/ADAPTER.md), [all six tasks](../../../benchmark) |
| Multiple ways to choose a service | Compare held-out costs after selecting on earlier dates. Check fixed policies and adverse results too. | [Quarterly choices and all rates](../../../experiments/records/RESULTS.md) |

[The smaller numerical kit](../README.md) covers the solar and electricity comparison. For electricity alone, `python -IBS reproduce/records/paper/deletion.py --records records` works from a main checkout with that study extracted as `records`. The [SQL calculation](deletion_sql.py) runs as part of the full numerical replay.

## Reproduce the paper

Use a short path. **Run these commands at the root of the extracted [full kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/paper/SpaceWx-Bench-KDD.zip)** with three fresh output paths. The source checkout omits the numerical archives. Read the [full guide](BUNDLE.md) before installing anything. Use the PDF at the root. Nested articles document their own historical editions.

| Output | Command | What is checked |
|---|---|---|
| [Quick receipt](receipts/quick.json) | `python -IBS check.py demo --mode quick` | The common set of 146 missing dates, the April example, grouped deletion and the solar boundary cases |
| [Audit receipt](receipts/audit.json) | `python -IBS check.py out` | Adds earlier six-task checks, example model submissions, archived estimates and article checks |
| [Numerical receipt](receipts/replay.json) | `python -IB check.py rerun --mode replay` | Also reruns the published studies from the supplied numerical inputs, including all budgets of the one-entry comparison |

Use CPython 3.11 for all three. Only the last needs NumPy and threadpoolctl from `requirements.txt`. After a run compare `complete.json` with the receipt for that row. [Cross-platform checks](cold-start.json) include a Linux replay with the system London time zone and an independent Windows run. [The evidence map](EVIDENCE.md) distinguishes recomputed quantities from retained fits. No run refits every model from raw spacecraft data.

The paper is a review draft with the byline pending. The optional [PDF check](check_review_pdf.py) uses PyMuPDF 1.26.5. It returns status 2 for the supplied preview because the byline is incomplete. It is separate from the numerical acceptance tests. [Layout report](receipts/preview.json) · [13 negative controls](receipts/layout-checks.json) · [Exact claim groups](receipts/replay-claim-groups.json) · [Example audit](receipts/replay-example.json)

[Design and chronology](../../../experiments/records/README.md#what-was-fixed-when) · [Method and limits](../../../experiments/records/METHOD.md) · [Data rights](../../../experiments/records/RIGHTS.md) · [Source credit](CREDIT.txt) · [Earlier six-task archive](../../transfer/history/README.md)

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link, including in adaptations, and require the same attribution and onward requirement in further sublicences. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalog](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Preserve source notices in both components.
