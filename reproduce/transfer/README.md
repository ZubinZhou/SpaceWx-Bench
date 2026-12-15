# SpaceWx-Bench · What Does a Forecast Update Add?

**First transfer edition.** The [revised article and package](history/README.md) also test whether a late report may enter later history. The links and commands below reproduce the first edition.

[Complete download](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/7471f9eae5f5f4f5cbaca84cea12bf6dca3b030c/companions/transfer/paper/SpaceWx-Bench-KDD.zip) · [Review PDF](https://github.com/ZubinZhou/SpaceWx-Bench/blob/7471f9eae5f5f4f5cbaca84cea12bf6dca3b030c/companions/transfer/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/7471f9eae5f5f4f5cbaca84cea12bf6dca3b030c/companions/transfer/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Evidence map](kit/EVIDENCE.md) · [Data terms](kit/SOURCES.md) · [Checksums](https://github.com/ZubinZhou/SpaceWx-Bench/blob/7471f9eae5f5f4f5cbaca84cea12bf6dca3b030c/companions/transfer/paper/SHA256SUMS) · [Fixed version and recovery](RELEASE-20261216.md)

**Which record should a benchmark keep?** A file can supply several forecasts. If it is missing, all of those uses may switch together. Keeping the error pairs at every lead can still lose the information needed to decide whether the update helps. The manuscript studies this question and the roles of verification, model choice and missing forecasts across six tasks.

## See the effect without fitting a model

[Save the offline viewer](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Explore.html), then open it in a browser. Choose the later Belgian period and the direction rule. Set the maximum to **250**. Keeping the actual file links guarantees a reduction of 0.0492 solar flux units (sfu) per use. Retaining the same errors by lead and month without their links allows a loss of 0.0012. Set the rate to 5%. Now the two answers agree.

* The conflict recurs somewhere in each of five historical panels. **No single rate** produces it in more than two. Only 30 of 48 full decision years, counted by archive, show it. The centers share targets but issue at different times. [All rates and comparisons](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Transfer-tables.zip) · [Results](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/RESULTS.md) · [Methods](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/METHODS.md)
* Matching numbers do not establish an issue time. On 664 of 4,022 earlier Belgian dates with matching forecasts the table time passes a deadline that the printed times fail. Two exports can also disagree on a vector even when every value occurs in the text. [Clock check](kit/CLOCKS.md) · [Version example](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/TABLE.md)
* Substituting two US products changes the gain from 0.963 to 0.578 sfu. Four dates explain 80% of the observed drop. The simultaneous month and quarter bands for this difference include zero. [Product comparison](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/RESULTS.md) · [Edition bounds](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/RESOLUTION.md) · [Literal-field check](#inspect-the-reported-fields)

These are historical stress tests. The records do not establish the frequency of delays, a user's receipt time or the result on new dates.

## Audit the whole article

Use the **outermost** PDF and sources in the [complete ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/7471f9eae5f5f4f5cbaca84cea12bf6dca3b030c/companions/transfer/paper/SpaceWx-Bench-KDD.zip). Compare its SHA-256 with `52f32681d52325a6715907cd5ed71a0a108ad3d51e0f5ea3bd4f91c3162adfd0`. The byline awaits author confirmation. Extract to a short writable path. With CPython 3.11 and no installed packages run

```sh
python -IBS check.py out
```

Read `out/complete.json` and `out/claims.json`. See `out/entry/compared.json` for an independent midpoint submission to all five panels. The earlier US models and selection exercise are in `out/action/Start-here.html`. For the numerical replay, install the hash-locked requirements in a fresh environment and run `python -IB check.py rerun --mode replay`. See [commands for both systems](kit/README.md), [verification record](cold-start.json) and [study checks](study-verification.json). This reproduces the public analyses. Some upstream refits require the original observation versions.

For just the transfer study, take the [small standalone ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/SpaceWx-Bench-Transfer.zip) and use `python -IBS quick.py fresh` in the extracted `transfer/` directory. Try the [CSV entry tutorial](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/ADAPTER.md) with your own forecasts. A separate [two-file example](kit/README.md#work-on-a-different-problem) works on loss differences from other domains.

The optional [decision-window check](ASOF.md) removes later rows before selecting any report. It reproduces all issued records and separately tests the fallback by withholding an admitted input.

## Inspect the reported fields

The reading and three forecasts are parsed from each archived product. In a diagnostic formulated after inspection we compared the **literal** `:10cm_flux:` row with both A-index vectors in all 978 eligible DAYPRE messages. On 27 February 2024 it reads `8 5 5`, exactly matching `A_Planetary`. There are no other such matches and none to `A_Fredericksburg`. This rules out a misplaced parser row for those three numbers. It cannot identify the origin of the values. They remain unchanged.

For this optional check, first follow [source recovery](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/README.md) and use the corresponding `inputs.zip` and raw directory. From here run `python -IBS literals.py path/to/inputs.zip path/to/raw`. Compare with [the field record](literals.json). The [independent Belgian check](kit/CLOCKS.md) also uses raw data. Neither diagnostic reads the verification series. Public data may change, so the main replay uses the frozen numerical inputs.

## Archive and attribution

Keep the project and source URLs with copies of [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/) data and the [ROB forecast table](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). See the [data conditions and credits](kit/SOURCES.md) before use. The source code is under MIT. Data retain provider terms.

The [preceding article](../action/RELEASE-20261215.md), its methods and its materials remain intact. Earlier manuscripts nested in the ZIP are historical records.
