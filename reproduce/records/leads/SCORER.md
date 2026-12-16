# Can the scorer answer my question?

[Results](README.md) · [Original three-file tutorial](https://github.com/ZubinZhou/SpaceWx-Bench/blob/21159710f512b132b28ae9afe82403bb41a7e540/experiments/records/TOOL.md) · [Reproducible boundary tests](scorer_test.py)

## Pick a query first

| Question | Ordered forecast adapter | Requirement |
|---|---|---|
| What happens if these particular reports go missing? | Repeat `--lost ID` for each release. Omit `--budget`. | Any supported order of fixed alternatives. Standard library. Use the release ID rather than a non-unique date. |
| Which combination is worst, with up to 14 exposed reports in the roster? | `--budget k` enumerates subsets through size k. | Standard library. The cutoff of 14 refers to the entire exposed roster, not the requested k. |
| Which combination is worst, with 15 or more exposed reports? | `--budget k` uses the interval solver. | NumPy and consecutive report IDs in chronological order for each nonzero interaction, with representable integer coefficients. |
| Does losing a report change how a later prediction is computed? | Model the rule separately. | The D6 direction rule uses a lagged reading. Run [the dedicated replay](README.md#reproduce-offline) for this historical analysis. |

A forecast may be the newest available version today and a backup tomorrow. First seal the calendar and ordered versions, without verification. Retain the printed digest independently. Later pass the digest and the verification file to `score`. A seal checks the supplied files. It cannot establish that training was causal or that a forecast really arrived by its stated time.

**Why a larger search can fail.** In release order A, B, C, suppose C falls back to A and B serves a different stream. A nonzero effect requiring both A and C is not a consecutive interval. With more than 14 exposed releases the generic search refuses such a history, even for a two-loss budget. A named replay still works. Interleaving by itself is insufficient to diagnose failure, since terms can vanish after summing over uses. A refused search is not evidence that adoption is safe. Keep the original order and report the limitation. Removing inconvenient reports or treating a rejected run as zero loss changes the question.

Run `python -IBS scorer_test.py` for the 14 and 15 report boundary. With NumPy installed use `python -IB scorer_test.py --full`. The test checks all zero-, one- and two-report replays against direct removal in each synthetic feed. It includes a contiguous 15-report example and an interleaved example with no nonzero interactions. The [scorer](scorer/lossbook.py) and [solver](scorer/outages.py) here are byte-identical copies from the fixed study. No original scorer has been changed.

## Which electricity service has a backup?

**In the displayed GB comparison the reference keeps a protected copy of yesterday's forecasts.** The proposed service loses access to the specified releases. The protected copy is a modeling choice. A policy where both sides lose the same publications is a different comparison.

| GB demand scenario | Lead days | First loss count erasing a strict gain | At most 146 losses, mean error saved |
|---|---|---:|---:|
| Next-day return, protected reference | 2–13 | 216 | +11.90 MW |
| Permanent, protected reference | 2–13 | 17 | −372.68 MW |
| Permanent, both sides lose the same publications | 2–13 | 670 | +34.65 MW |

These are separate worst cases on 17,484 verified uses with no run cap. The 17-report result involves an extended outage and an emergency fallback. Protection of the old forecast changes both the question and the answer.

**The two-day cap is a separate test.** The comparison shown on the project homepage uses days 2–12, a protected reference and at most two adjacent missed publications. All 16,027 scored uses have an archived alternative. The first loss counts are **218** for recovery and **129** for permanent loss. On one set of 146 dates chosen against the permanent rule, the gains are +19.18 MW and −4.94 MW respectively. Even the worst set for recovery saves +12.23 MW. These dates are chosen after scoring. None of these results measures actual delivery, estimates failure probability or warrants operational use.

[Original study](https://github.com/ZubinZhou/SpaceWx-Bench/blob/9838b71f862727a5a74be186bac2d9c567f853fa/experiments/records/RESULTS.md) · [Source conditions](RIGHTS.md) · [Credits](CREDIT.txt)

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain this credit and link with copies and adaptations. Require the same credit and onward condition in further sublicences. No endorsement is implied.
