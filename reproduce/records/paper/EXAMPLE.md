# One real forecast, two questions

**If I can tolerate any two missed releases, what is the worst score?** This question allows the evaluator to choose up to two dates. **What if the releases on 6 and 7 April never arrived?** This question specifies the dates. An archive that answers the first can fail to answer the second. The example below changes only one value of a recorded series. It does not describe a second provider.

## Try it in a main checkout or the extracted paper kit

Use CPython 3.11. In the source checkout start in `reproduce/records/paper`. In the unzipped paper kit start at its root. These two commands need only the standard library, no downloads and no output directory.

```sh
python -IBS try_archive.py --plan-only
python -IBS try_archive.py
```

The first command uses the [calendar](april-calendar.csv) and [releases](april-releases.csv). It does not read [verification](april-truth.csv). Retain only the latest two options and all release identities. If two reports can be missing, the tool identifies one value to keep, 31,580 MW on 5 April. That is a prediction of the peak on 9 April. Times are UTC. The UK settlement day begins at 23 UTC on 8 April.

For the second command, the program makes an alternate copy in memory. It fills the omitted forecast with the 2 April value of 31,300 MW, available then. The reported 7 April forecast also happens to be 31,300 MW. The reference has a protected copy of 6 April's 31,930 MW forecast. The peak was 31,714 MW. Publication times, exposures, reference and observations stay fixed.

| Which reports are unavailable? | Error with the recorded history | Error with the altered history | Savings against the protected error of 216 MW |
|---|---:|---:|---|
| None | 414 | 414 | Both −198 |
| 7 April alone | 216 | 216 | Both zero |
| 6 and 7 April | 134 | 414 | +82 and −198 |

Only the last row uses the changed value. Among all 8,192 subsets of 13 reports the histories disagree exactly when both 6 and 7 April are missing but 5 April survives. The other ten reports can be present or absent. This yields 1,024 different answers. Both histories have the **same worst score at all fourteen budgets** because even losing nothing already costs 198 MW, and the change never makes this use worse than that. Zero is the first nonpositive budget for both.

## Does this persist beyond one decision?

For the sparse calendar (+2, +7, +13 days) over 2022–25, the two versions still agree on **all 1,462 worst scores**, including a positive ordinary gain and first nonpositive budget 20. When only the indicated two dates disappear, total absolute-error savings are 271,639 and 271,359 across the same 4,371 verified uses. The difference in mean gains is only 0.064 MW. Both aggregate gains are positive. The shared curve loses information about a specific query even when the overall ranking stays the same.

This is an explanatory calculation after inspecting Table 4. Read [the question and scope](QUESTION.md) and [expected output](worked.json). The complete test uses the planner and two independent algorithms for the budget curve, then checks every value against the published sparse baseline. After a numerical replay from the paper kit run the following command at its root, with NumPy available.

```sh
python -IB try_archive.py --full rerun/results
```

In the smaller records study point `--full` to the output of `run.py`. The argument must refer to a directory with `checks/adapter` and `primary`. To test another archive follow [the interface guide](ARCHIVE.md). The demonstrations use permanent loss of a dated release. We do not estimate the chance of any such event or the value of real delivery.

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link and require the same in further sublicences.
