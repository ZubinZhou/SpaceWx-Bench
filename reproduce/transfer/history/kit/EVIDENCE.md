# Map from decisions to evidence

A user of SpaceWx-Bench asks how the same service would have acted without an update, and which uses of a report or outcome must be changed together. The benchmark retains deadlines, version candidates, substitutions, shared targets and fallbacks as relevant to the task. It does not combine the six losses into one leaderboard.

## Check one claim

In the complete archive run `python -IBS check.py out`. For the five pooled periods start with `out/quick/metadata.csv`. The late-history sensitivity is in `out/history/`. For the original transfer tables, extract `Transfer-tables.zip` and open `tables/`. In numerical mode the corresponding recomputation is in `rerun/report/tables/`. After the audit the detailed methods and [source identities](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/SOURCES.md) are in `out/transfer/`.

| Question | Evidence | Interpretation |
|---|---|---|
| Does adding a forecast to a model help? | Table 2 and Fig. 2, `out/action/audit.json`, `out/action/matching/` | Incremental and standalone comparisons have different references. The original two US periods retain their fitted models. |
| Does the ambiguity transfer? | Table 4, `linked.csv`, `metadata.csv` and complete curves in `curves.zip` | A positive linked guarantee can disappear without the file association. The gain column uses `mae.csv` on the full scored schedule. |
| What if a late report is kept for tomorrow? | Section 4, Appendix B and `out/history/` | Two rules, both applied on all five panels. The [history note](HISTORY.md) explains the first reproduction discrepancy. |
| Is it important at common service levels? | `grid.csv`, `margins.csv` and `overlap.csv` | The primary rule differs at none of the six coarse rates. The full integer curves show the exact intervals. |
| How much depends on the sample? | Tables 11–12, `years.csv`, `delete.csv`, `aligned.csv`, `later.csv`, `means.csv`, `stability.csv` and `year_mix.csv` | The centers share outcomes. Integer crossing frequencies are sensitivities. A pooled gap need not hold for a single year. |
| What changes under another product? | Table 8, `products.csv`, `availability.csv`, `identity.csv`, `influence.csv`, `bias.csv` and `editions.csv` | Distinguish coverage and common-value changes. The edition range holds availability fixed. The low-value exclusion follows inspection. |
| Do identical numbers establish availability? | Section 7 and Appendix B, `out/clocks/coverage.json` and `out/clocks/clocks.csv` | [Clock test](CLOCKS.md). Among 4,022 earlier matched dates, the table permits 664 more at 13 UTC. The timing comparison uses no outcomes. |
| Does one identifier recover a version? | `out/quick/witness.json` and `out/transfer/TABLE.md` | Two responses have identical historical keys. One date illustrates a combination of values absent from the original text. |
| Does filtering validation matter? | D2, Fig. 3 and Tables 5–6, `out/action/Start-here.html` | The number of different choices is easier to establish than a future advantage. |
| Are timing and missing outcomes shared? | D1, D3, D4, D5, Table 7 and `out/us-kit/EVIDENCE.md` | Preserve the calendar, report version, alternative decision and shared verification. Each task has its own units and assumptions. |

## What the tests establish

* Both modes compare the SQL and Python schedules, report identities, forecasts, thresholds and product contrasts under the two [history rules](HISTORY.md). Numerical mode also runs the [decision window test](ASOF.md) for the original issues.
* The lightweight path checks the primary counts and archived result identities. The full transfer replay verifies 153 output identities. Compressed members are checked by their own contents, allowing a different compression implementation. Stored download identities also bind the original ZIP bytes.
* Numerical transfer checks include direct source-to-output calculations, integer optimization, block resampling, the complete schedule and the two-step restriction. Optional recovery of raw source files is separate. The joint calendar perturbations and version envelopes use data fixed for this edition. No receipt times are estimated.
* The older package independently tests its own full study and preceding evidence. Its replay checks 59 files, including newly fitted US forecasts in that study. The D2 selection uses historical loss arrays. Some spacecraft and bulletin calculations use stored blocks, orbits, issued estimates or loss summaries. Rebuilding every upstream fitted model requires other observation versions and access rights.
* `article.py` regenerates the four added table bodies and checks major text claims, all 135 earlier anchors in 27 groups, and preservation of 49 inherited source files. It applies eighteen in-memory alterations to ensure the checks fail. The earlier group names retain earlier table numbers. These are finite phrase and number checks. They cannot certify the meaning of every sentence.
* The reference PDF is a draft with a pending byline. `python -IB check_review_pdf.py file.pdf` is optional and needs PyMuPDF. Code 2 indicates that byline confirmation is required. Code 1 signals a layout issue. Code 0 covers mechanical checks only. The review PDF has to be checked again after any real author edits.

## What remains unknown

The tests are retrospective and project-run. They cannot establish causal information gain, independent external adoption, future generalization, subscriber receipt, or economic benefit. Shared dates and historical observations limit independence. A coherent clock is a prerequisite for the simulated comparison. A service-level claim would additionally need a defined receiving system and its receipt and version log.
