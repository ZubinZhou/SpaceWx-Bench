# When a three-lead gain hides a failure at 45 hours

[Decision grid](GRID.md) · [240 comparisons](decisions.csv) · [Same-date checks](consequences.csv) · [Method and field definitions](METHOD.md) · [Scorer limits](SCORER.md)

**Check the lead you will use.** A daily bulletin supplies several forecasts. A missing report can also take away a reading needed later. Averaging over the leads and evaluating a single lead answer different questions.

This is a post-hoc analysis of the [fixed SpaceWx-Bench study](https://github.com/ZubinZhou/SpaceWx-Bench/blob/9838b71f862727a5a74be186bac2d9c567f853fa/experiments/records/RESULTS.md). An independent review highlighted the 45 h case after the pooled results were available. We checked all five panels, both original calendars and the six original rates. No new reports, training, forecasts or test periods enter this comparison. The paper and original release remain unchanged.

## One change in recovery

Take the 981 US reports with three verified forecasts in the 2024 to September 2026 target window. Allow up to 98 reports to miss their deadlines. The entries are the **minimum mean absolute error saved** by the direction rule relative to repeating the current reading, in solar flux units (sfu). Each column optimizes the set of missing reports separately. Positive means that switching helps for every allowed set.

| Lead | Back by next decision (T) | Permanently absent (P) | First count without a strict gain, T / P |
|---|---:|---:|---:|
| All three | +0.166 | +0.078 | 131 / 113 |
| 21 h | −0.193 | −0.392 | 42 / 23 |
| **45 h** | **+0.115** | **−0.058** | **116 / 91** |
| 69 h | +0.179 | +0.045 | 118 / 103 |

At 45 h the two guarantees differ for budgets of **91 through 115 reports**. Only the 10% point falls in that range among the six rates. On the full schedule the budget is 100 of 1,001 exposed reports. The minima are +0.098 and −0.073 sfu over 1,004 uses. These calendars overlap.

**Hold the dates fixed.** Choose one set of 98 issue dates attaining the 45 h permanent minimum. On those same dates, 45 h saves **+0.271** if reports return, versus **−0.058** if they stay missing. The three-lead average still saves **+0.190** under permanent loss. All three numbers use the same missing reports. The permanent rule denies a trend input to 92 later uses with an available current report. Compared with recovery, 75 errors increase, 10 decrease and 7 stay the same. The net increase is 322.5 sfu summed over the 981 uses.

## Three errors from adding single losses

If one report disappears and a later report is also lost, the second forecast no longer needs the first as a trend input. Adding isolated effects can count damage that never occurs. Here are **all** resulting disagreements with the exact permanent calculation on the complete triples.

| Panel and lead | Rate | Approximation S (sfu) | Exact P (sfu) |
|---|---:|---:|---:|
| Belgium 2013–26, 31 h | 5% | −0.032 | +0.030 |
| Belgium 2013–26, 55 h | 5% | −0.048 | +0.007 |
| US 2024–26, 69 h | 10% | −0.046 | +0.045 |

For the US 69 h case, replaying the 98 dates chosen by the approximation gives **+0.150** sfu. Even the true worst set leaves +0.045. See the [dates and interaction corrections](examples.json). Some margins are small. These signs are exact for the archived values and specified rules.

Per calendar there are 90 individual-lead comparisons and 30 pooled comparisons. Changing recovery changes one individual decision. Adding singleton effects instead of computing permanent loss exactly gives three wrong decisions. The same cells recur on the full calendar. **No pooled decision changes** across these three tests at the six rates. Repeated targets and overlapping years preclude treating cells as independent trials. Dates are chosen after scoring. No failure probability or real-time performance is estimated.

## Reproduce offline

Use CPython 3.11. The [standalone download](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/leads/SpaceWx-Bench-Lead-Audit.zip) includes the unchanged records study. Extract once and leave `SpaceWx-Bench-Records.zip` closed. From a source checkout instead, put the [pinned study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/96a8e81bdc0a6ae4d51ddf6e6b40171264c2cac8/companions/records/SpaceWx-Bench-Records.zip) beside `check.py` or pass its path as a positional argument. Run these commands in the directory containing `check.py`.

```sh
python -IBS check.py
```

The standard-library check reconstructs all T and S grid scores, reads the original pooled results, independently solves selected P budgets, replays each highlighted set, and tests the scoring interface. For **all** budgets install NumPy 2.2.6 in a separate environment. [Wheel hashes](requirements.txt) cover Windows and Linux x86-64. Only installation needs a package source.

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python -IB check.py --full
```

Both modes compare the included scores, [quick](checks/quick.json) or [full](checks/full.json) receipt and [manifest](SHA256SUMS). The full run checks 107,361 individual and 35,787 pooled budget positions. [Coverage and assumptions](METHOD.md) explain the distinction between computing a new result and checking an earlier table.

SpaceWx-Bench, scientific use. See [source terms](RIGHTS.md), [solar provenance](solar/SOURCES.md) and [credits](CREDIT.txt). SIDC, RWC Belgium, Royal Observatory of Belgium ([archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalogue](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core)). Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain this credit and link with copies and adaptations. Require the same credit and onward condition in further sublicences. No endorsement is implied.
