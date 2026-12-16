# SpaceWx-Bench: When Do Forecast Updates Help?

[Read the paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/records/review/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable LaTeX](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/review/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Small offline article check](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/review/SpaceWx-Bench-Article.zip) · [Numerical study](https://github.com/ZubinZhou/SpaceWx-Bench/tree/9838b71f862727a5a74be186bac2d9c567f853fa/reproduce/records/paper) · [D6 lead audit](https://github.com/ZubinZhou/SpaceWx-Bench/tree/05e0ba88da88bca0611bf6e44fc657e3210ed78c/reproduce/records/leads)

**Would your forecast still improve if the report you missed today could also be an input two days later?** Keep the deadline and the obligation to predict. Replace missing inputs by the declared alternatives. Report error at the lead you use and over the full service.

The article is a review draft with author details pending. Pages 1–8 contain the main paper. Two preserved releases supply the numerical evidence. Their embedded manuscripts and directions refer to their own editions. No observation, model, target date or protocol was added for this rewrite.

## A five-minute reading route

| Question | Read | Reproduce or inspect |
| --- | --- | --- |
| Can the service pass while one lead fails? | Figure 1 and Section 4, Table 17 | [Every sign](https://github.com/ZubinZhou/SpaceWx-Bench/blob/05e0ba88da88bca0611bf6e44fc657e3210ed78c/reproduce/records/leads/GRID.md), [same dates](https://github.com/ZubinZhou/SpaceWx-Bench/blob/05e0ba88da88bca0611bf6e44fc657e3210ed78c/reproduce/records/leads/consequences.csv) |
| Which prediction is due, and what may change? | Table 1 and Section 2 | [Clock conventions](https://github.com/ZubinZhou/SpaceWx-Bench/blob/35cfc77f1c1d59d8de9fd37fce1f9cc37e7bc10b/reproduce/transfer/history/kit/CLOCKS.md) and [sources](https://github.com/ZubinZhou/SpaceWx-Bench/blob/05e0ba88da88bca0611bf6e44fc657e3210ed78c/reproduce/records/leads/solar/SOURCES.md) |
| Why can deletion and single failures miss an effect? | Figure 2, Sections 3 and 5, Tables 3–4 | [Two releases](https://github.com/ZubinZhou/SpaceWx-Bench/blob/9838b71f862727a5a74be186bac2d9c567f853fa/reproduce/records/paper/EXAMPLE.md), [retention test](https://github.com/ZubinZhou/SpaceWx-Bench/blob/9838b71f862727a5a74be186bac2d9c567f853fa/reproduce/records/paper/ARCHIVE.md), [deletion](https://github.com/ZubinZhou/SpaceWx-Bench/blob/9838b71f862727a5a74be186bac2d9c567f853fa/reproduce/records/paper/BASELINE.md) |
| Is it worth changing the model or requesting a new measurement? | Sections 4, 6–7, Tables 5–6, Figure 4 | [Six tasks and evidence](https://github.com/ZubinZhou/SpaceWx-Bench/blob/9838b71f862727a5a74be186bac2d9c567f853fa/reproduce/records/paper/EVIDENCE.md), [input selection](https://github.com/ZubinZhou/SpaceWx-Bench/tree/21159710f512b132b28ae9afe82403bb41a7e540/experiments/records) |
| How do I try my forecasts? | Section 8 and Appendix G | [Solar template](https://github.com/ZubinZhou/SpaceWx-Bench/blob/35cfc77f1c1d59d8de9fd37fce1f9cc37e7bc10b/experiments/transfer/ADAPTER.md) and [ordered forecasts](https://github.com/ZubinZhou/SpaceWx-Bench/blob/05e0ba88da88bca0611bf6e44fc657e3210ed78c/reproduce/records/leads/SCORER.md) |

### Reconcile the two 45 h gains

For the 981 recent US reports with three verified leads, at most 98 releases can fail. Minimizing separately gives **+0.115** with recovery and **−0.058** without it, in solar flux units of mean absolute error saved. Fix the dates attaining the second minimum. On those dates the first number becomes **+0.271**. The difference is 322.5 divided by 981. At the same dates with permanent loss, the pooled gain is **+0.190**. Reoptimizing the dates for the pool gives **+0.078**.

This is a post-hoc stress test. Only one of 90 lead-specific comparisons changes sign with recovery per calendar. None of 30 pooled ones does. The two calendars overlap. All dates are historical, with no subscriber delivery observations. The emergency reserve, exposure of the reference and run length also matter for electricity demand.

Download the small article check for the PDF and ZIP or place those two files beside `check_article.py`. The [verification record](article-check.json) identifies the replay outputs and the small download.

## Reproduce the article

1. Download and extract the [article check](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/review/SpaceWx-Bench-Article.zip). From that directory run `python -IBS check_article.py` with CPython 3.11. It checks both article files, 63 groups of selected anchors from the earlier study and six groups for the lead analysis, including all 15 rows of Table 17. It also drops one anchor per group to check that the mismatch is detected. This is a comparison to preserved outputs. It cannot validate scientific interpretation. The editable archive contains the vector graphics, drawing programs and build notes.
2. For independent numerical replay download the two original ZIPs below and keep them together. Run `python -IBS check_article.py --packages PATH_TO_ZIPS`. This checks the exact versions. Extract each ZIP separately to a short writable path. Never mix their `check.py` files. Use a new output directory for each run.
3. In the [combined study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-KDD.zip), run `python -IBS check.py demo --mode quick` for the GB outage on shared dates. Use `python -IBS check.py audit` for the six-task evidence audit. In the [lead audit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/19a7bfb9cef3974133f9a1eea8e3e901abeae66a/companions/records/leads/SpaceWx-Bench-Lead-Audit.zip), run `python -IBS check.py` for the grid and selected optimality checks.
4. For full computation use CPython 3.11 on Windows or Linux x86-64. In the combined study install `python -m pip install --only-binary=:all: --require-hashes -r requirements.txt` in an isolated environment. Its pinned NumPy also covers the lead audit. From the combined study run `python -IB check.py out --mode replay`. In the lead audit directory run `python -IB check.py --full`. Each of these commands can operate offline once the wheels are installed. Back in the article check directory add `--claims PATH_TO_COMBINED_STUDY/out/claims.json` to the first command to compare the regenerated evidence with this article. The [source guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/9838b71f862727a5a74be186bac2d9c567f853fa/reproduce/records/paper/BUNDLE.md) gives earlier modes. Some raw-data refits require historical versions and source permissions.

| Preserved file | SHA-256 |
| --- | --- |
| Article PDF | `a18d519031c538e241a5ef2aff6601b21cde68746d023d1df6412a31cfbb89c9` |
| Editable ZIP | `f3da343614b0642dea78ff4eb6add70f3c469be37067bb3718a46f9bc5306bc8` |
| SpaceWx-Bench-KDD.zip | `943e9a9ffc233b24418c0df87a64d71c79881d98de459e96fc78821de385d1c2` |
| SpaceWx-Bench-Lead-Audit.zip | `be4d425ed8aacc529d130a7d94385eaba373608fc2f116c67017357b813b87ff` |

The combined kit's `claims.json` describes the earlier source. We preserve its identity and test its selected anchors against the new source separately. Table numbers in earlier guides belong to their original publications. The inherited 49-file archive replay and six-task evidence are distinct from the newer 143,148-position D6 verification. They overlap and their counts should not be added.

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link, including in adaptations, and require the same attribution and onward requirement in further sublicences. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalog](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Preserve source notices in both components.
