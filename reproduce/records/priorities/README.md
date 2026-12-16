# SpaceWx-Bench · When Do Forecast Updates Help?

One daily bulletin can supply forecasts for three deadlines and a reading for later decisions. An average score can hide a loss for the user who needs the first day. The records here let you change those priorities, withhold the **same** bulletin everywhere it is used and inspect the decisions that change.

[Paper PDF](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/records/priorities/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable source and vector figures](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/priorities/SpaceWx-Bench-KDD-2027-Overleaf.zip) · **[Download the article kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/priorities/SpaceWx-Bench-Priorities.zip)** · [Numerical study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/683c9855195b99e6886cbc8150489be471c31cca/companions/records/horizon/SpaceWx-Bench-Horizons.zip) · [Project](https://github.com/ZubinZhou/SpaceWx-Bench)

Use the article kit for the current manuscript, viewer, examples and checks below. Earlier numerical packages contain earlier texts and preserve their original file names. **The main branch is a guide and source listing.** Extract the article kit to a short new path for the complete runnable folder. All examples start there.

## Inspect a decision

Open `Weights.html` locally. No server or account is needed. Keep the US 2024–September 2026 complete reports and a budget of 98 out of 981. Ratios refer to the 21, 45 and 69 hour leads, in that order.

| Weight ratio | Returns by tomorrow | Stays missing |
| --- | ---: | ---: |
| 1 ∶ 1 ∶ 1 | +0.166 | +0.078 |
| 2 ∶ 1 ∶ 1 | +0.113 | +0.027 |
| 3 ∶ 1 ∶ 1 | +0.074 | −0.027 |

These are worst reductions in mean absolute error in solar flux units. Positive favors the fixed direction rule over repeating the reading. The viewer classifies the sign over the full triangle and can show a violating set. It can give a different admissible set from the one minimizing the exact score. [Run the exact scorer or add forecasts](SCORING.md).

| Question | Read | Try |
| --- | --- | --- |
| Which predictions share a report? | Figure 2 and Table 1 | Rebuild the six-use example with `figure-source/report.py` in the editable source. |
| Are per-lead and pooled scores enough? | Table 2 and Appendix B | [Three reports](https://github.com/ZubinZhou/SpaceWx-Bench/blob/010e8680518f58272b3a0296c05b66129b5df1cf/reproduce/records/horizon/THEORY.md) and [a real-score join test](join/README.md). |
| Is a short lead more sensitive? | Table 3 and Appendix G | Change the damage allowance while keeping all predictions fixed. |
| Does selection help? | Table 5 and Table 6 | Compare later costs against every fixed option. D2 also checks selection with and without incomplete inputs. |
| Can I apply the test elsewhere? | Section 5 and Appendix D | The [ordered scorer](https://github.com/ZubinZhou/SpaceWx-Bench/blob/21159710f512b132b28ae9afe82403bb41a7e540/experiments/records/TOOL.md) accepts dated alternatives for a scheduled use. |

## Run offline checks

With CPython 3.11, `python -IBS check_article.py` checks the supplied paper, selected claims and file hashes with no third-party packages. It recomputes selected numbers from the tables and tries removing one anchor per evidence group. This is a consistency test. It cannot assess the meaning of every sentence.

For the end-to-end check, put these files **without extracting them** into `kits`. The optional first command downloads only these pinned files. Skip it when working offline.

| Package | Starting point |
| --- | --- |
| [SpaceWx-Bench-KDD.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/SpaceWx-Bench-KDD.zip) | Earlier six-task evidence, transfer, matched calendars, forecast records, GB replays and SQL checks. |
| [SpaceWx-Bench-Lead-Audit.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/19a7bfb9cef3974133f9a1eea8e3e901abeae66a/companions/records/leads/SpaceWx-Bench-Lead-Audit.zip) | All 240 pooled and lead-specific comparisons on two D6 rosters. |
| [SpaceWx-Bench-Horizons.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/683c9855195b99e6886cbc8150489be471c31cca/companions/records/horizon/SpaceWx-Bench-Horizons.zip) | Weight regions, fitted and fixed comparisons, year checks and delayed-feedback selection. |

```sh
python -IBS get_studies.py kits
python -IBS reproduce.py kits quick
```

Quick mode checks hashes, designated replays and the two-stage participant interface. It reads stored results where optimization would otherwise be required. For numerical replay use an isolated CPython 3.11 environment on Windows x64 or Linux x86-64. Use that environment's interpreter for the last two commands. The requirements file pins both packages by wheel hash. For offline installation add `--no-index --find-links WHEELS` to the install command.

```sh
python -m venv env
python -m pip install --only-binary=:all: --no-deps --require-hashes -r requirements.txt
python -IB reproduce.py kits replay --mode replay
```

For example use `env\Scripts\python.exe` or `env/bin/python`. The workflow needs no network after the packages and wheels are available. Choose new output directories. Logs, results and `receipt.json` stay there. Compare the SHA-256 of `receipt.json` with [the public cross-platform record](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/records/priorities/verified.json) for the same mode. A deliberately incomplete byline yields status 2 in the separate optional `check_review_pdf.py`. The numerical checks have no dependency on an author list.

Replay recomputes the retained experiments from versioned numerical records, including the weight bounds, the join audit and the control submitted through a separate CSV producer. Existing models, validation sequences and issued alternatives are reused where specified. The [six-task guide](https://github.com/ZubinZhou/SpaceWx-Bench/tree/9838b71f862727a5a74be186bac2d9c567f853fa/reproduce/records/paper) and [refit inventory](https://github.com/ZubinZhou/SpaceWx-Bench/blob/ed2595ef466cc03c2fab6e33ce18bce2069d6163/reproduce/COVERAGE.md) describe the earlier evidence and data needed to fit models again. The checks do not recreate every historical provider version. Some raw observations are restricted.

## Interpretation and provenance

A guarantee is conditional on the recorded targets, release budget, backup, deadline and loss function. The earliest and latest eligible inputs differ by task. Exposure also differs between complete reports and full calendars. See [protocols and clocks](https://github.com/ZubinZhou/SpaceWx-Bench/blob/010e8680518f58272b3a0296c05b66129b5df1cf/reproduce/records/horizon/METHODS.md), [the historical design](https://github.com/ZubinZhou/SpaceWx-Bench/blob/010e8680518f58272b3a0296c05b66129b5df1cf/reproduce/records/horizon/DESIGN.md), [later illustrations](https://github.com/ZubinZhou/SpaceWx-Bench/blob/010e8680518f58272b3a0296c05b66129b5df1cf/reproduce/records/horizon/NOTES.md) and [the separate join plan](join/PLAN.md).

The periods overlap. We saw the primary comparisons before testing priorities, and used already inspected archives for selection diagnostics. The results do not estimate the probability that a subscriber received a report, demonstrate a prospective forecasting advantage or predict satellite or grid operating costs. No deployment recommendation follows.

| File | SHA-256 |
| --- | --- |
| Current PDF | `27d043eb3eccb16db54a61fc6e1d648c4409ac238685dfa8a411ad50b3af3aaa` |
| Current Overleaf ZIP | `9464d82bdb833c1916bb51116760c3ad0001eb63047f2b30a01d3eff92f75bb3` |
| Six-task kit | `943e9a9ffc233b24418c0df87a64d71c79881d98de459e96fc78821de385d1c2` |
| Lead audit | `be4d425ed8aacc529d130a7d94385eaba373608fc2f116c67017357b813b87ff` |
| Weight study | `124f04dc6562bafea60a5c5d8a050b111df64ba8e9645095b84e8595dcb42e58` |

See [rights and restoration](RIGHTS.md), [software licence](LICENSE) and [credits](CREDIT.txt). The old `claims.json` is a verified input from the preceding six-task kit. The additional checks are in `priorities.py` and `check_article.py`.

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link, including in adaptations, and require the same attribution and onward requirement in further sublicences. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalog](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Preserve source notices with all components.
