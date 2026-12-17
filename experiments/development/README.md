# Dated development splits

**Using KP for the paper?** The [matched decision study](../choice/README.md) has equal dates across leads and its own entry API. See the [calendar crosswalk](crosswalk.csv), [aligned two-lead fits](matched.csv) and [two separate ridge entrants](ridge/README.md). In the full checkout, `python experiments/development/check_inputs.py D1` lists local file editions. See [D1–D3 preparation](../../docs/DATASETS.md#verify-local-editions).

[Task cards](../../docs/DATASETS.md) · [All 13 folds](manifest.csv) · [Reference scores](reference.csv) · [Model example](../support/examples/fit/README.md)

From the starter or repository root use Python 3.11 with NumPy 2.2.6.

~~~sh
python -m spacewx splits D5
python -m spacewx develop D5 --out fit-d5
python experiments/development/board.py --offline --out board
~~~

Read the per-fold train, validation and test decision counts in manifest.csv alongside the unique target counts. Check the training objective and validation choice before reading scores. Use the [full reference protocol](../../docs/LEADERBOARD.md) for D1–D3. The historical paper uses separate fitting pools.
