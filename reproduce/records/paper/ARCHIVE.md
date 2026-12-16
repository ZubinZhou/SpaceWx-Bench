# Test your own forecast archive

A curator can check a proposed data reduction before observing any outcomes. A reviewer can later test whether two completed archives give identical aggregate scores. These questions are different. Predictions can change while their errors cancel.

## 1. Start with one real decision

After `python -IBS check.py demo --mode quick`, use the following commands in the extracted root. No packages are required. The long arguments are SHA-256 digests of the two sealed ledgers. Replace them with independently saved values on your own data.

```sh
python -IBS preserve.py plan demo/example/observed.json a0a3baf766c1f69a912519f6e4b220f1ef6a220ca6c3d3f6d2f1e0db679fca72 --keep 2 --budget 2 --add additional.csv
```

The decision was due at 18 UTC on 7 April 2022 for the peak demand of the UK settlement day beginning **23 UTC on 8 April**. The calendar includes a protected forecast and a reserve. The two newest offers are from 7 and 6 April. With at most two losses the only extra value needed is 31,580 MW from 5 April. `additional.csv` contains its task, UTC target, release ID and value. The planner also returns a set of losses that exposes it. The output file must be new. No verification enters this step.

Try `--budget 1` without `--add`. Now no extra value is needed. Increasing `--keep` to 3 with the original budget gives the same conclusion.

## 2. Compare the scores

The alternate copy of the history replaces the hidden entry with 31,300 MW, using the older 2 April prediction. The other offers, times and all observed values are fixed. This is a constructed alternative and does not describe a second provider.

```sh
python -IBS preserve.py compare demo/example/observed.json a0a3baf766c1f69a912519f6e4b220f1ef6a220ca6c3d3f6d2f1e0db679fca72 demo/example/alternate.json 979b5027bd51328225d4c077d8421f2580f054e239495a89ff44c90db2806547 april-truth.csv --budget 2
```

With `--budget 1` the two archives agree for all named losses. With 2 the tool identifies 6 and 7 April. Absolute errors relative to 31,714 MW are 216 for the protected reference, 134 for the 5 April report and 414 under the alternate value. The total reductions are therefore +82 and −198 MW. These numbers describe one use. The entire sparse schedule is checked separately in numerical mode. Changing this one entry changes its summed gain on the same mask by 280, with no implication that the entire schedule changes sign.

## 3. Supply a different model

Use the [calendar](april-calendar.csv), [offers](april-releases.csv) and [verification](april-truth.csv) as a schema example. Use a single scale of signed integers and UTC times with second precision. A use is a deadline and task for one later target. Repeated uses of a target share its verification. Hold the schedule fixed, including empty uses. Supply a reference and a protected reserve known by the cutoff. The scorer uses the most recent surviving forecast at or before the cutoff.

1. Keep training and feedback separate from evaluation. Prepare a calendar before filtering for data availability. Set each release's exposure status before scoring. One ID can supply several targets at a shared timestamp.
2. Make an eligible ledger using the public tool. The command below recreates the example. Record the SHA-256 it prints independently and replace `PIN` with that value in the next commands. Run these commands only after the quick check has extracted the records study. Use a fresh ledger name.

```sh
python -IBS demo/records/lossbook.py seal april-calendar.csv april-releases.csv fresh.json
python -IBS preserve.py plan fresh.json PIN --budget 2 --keep 2
python -IBS demo/records/lossbook.py score fresh.json PIN april-truth.csv --lost 2022-04-06 --lost 2022-04-07 --budget 2
```

3. To evaluate a second version with changed forecast values, seal it separately. Keep all headers, IDs, order, calendars, references and protected predictions unchanged. Use `preserve.py compare` with the two pins. For arbitrary changes of task or service reissue and score it as a separate study.

## Guarantees and limits

* `plan` assumes that option identities and ordering, clocks, the reference and protected terminal remain available. It assumes the first `--keep` exposed offers of every use are retained. It joins the union across uses before finding additional values, so repeating the same forecast at several cutoffs does not require several copies. It returns missing **values**, not the minimum possible number of bytes. A failure of this check does not prove aggregate harm.
* `compare` uses verified cases only. It requires common choices in identical order, one protected reference per use and permanent removal by release ID. It compares summed absolute-error reductions under every labelled scenario up to the specified budget by grouping prefix loss increments. It returns a minimum-cardinality disagreement if one exists. The empty set is a valid disagreement when nominal scores differ. Equality of a worst-case curve alone is weaker. The result does not bound other models or losses.
* `lossbook.py score` additionally supports named masks and worst gains. Larger interval histories need `-IB` with NumPy for the curve. For the GB example, the dense 17,532-use calendar recovers every value from the first two options. The matching sparse calendar needs 2,918 extra values at budget 2 and 10,204 over all budgets. See `rerun/example/trace.json`. The computation uses release order and permanent suppression. Feedback clocks and prior-model training still require an external check. A hash does not establish time of receipt.
* For a new space-weather model use the [five-panel D6 template](https://github.com/ZubinZhou/SpaceWx-Bench/blob/35cfc77f1c1d59d8de9fd37fce1f9cc37e7bc10b/experiments/transfer/ADAPTER.md) or the detailed [task guides](https://github.com/ZubinZhou/SpaceWx-Bench/tree/main/benchmark). Neither a spacecraft observation nor a solar trend is automatically an ordered list of alternative forecasts.

[Return to the kit](README.md) · [All source notices](CREDIT.txt)

Contains BMRS data © Elexon Limited copyright and database right 2026. [Licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Preserve credit, link and the same onward requirement for further sublicences.
