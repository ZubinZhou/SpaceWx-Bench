# Contribute a check, model or correction

For a first contribution try [the training notebook](../experiments/support/examples/notebooks/Develop.ipynb). To report a problem use the [issue tracker](https://github.com/zubin-zhou/SpaceWx-Bench/issues). Provide your OS, Python and package versions, commit or archive checksum, exact command, task and fold, expected result and the first relevant error. Remove account names and private paths. For changed files report only the provider, edition and expected and observed checksums. Keep all restricted files, derived arrays, row-level forecasts and secrets local.

For a model proposal include a small runnable factory, dependency versions, seed, run command, score panels and verification counts. List the inputs available at decision time, missing-input rule, validation criterion and any prior test exposure. Freeze choices before evaluation. Compare on the same calendar, disclose abstentions and keep all periods and both transfer directions. An aggregate score alone is insufficient for review. See [reference results](../docs/LEADERBOARD.md).

Start with the [offline checks](../experiments/support/examples/tests/README.md) and the [package map](../spacewx/README.md). For a patch add a regression case. Run these from a clean extracted root with CPython 3.11 and NumPy 2.2.6.

~~~sh
python -m spacewx.selftest --stress
python -m spacewx.paired.test
python -m spacewx.test_splits
python experiments/development/board.py --offline --out check-board
~~~

Use **python -m spacewx.test_splits --parquet** with PyArrow installed. If you change local-source logic, rerun the affected task with pinned inputs and include only shareable aggregate checks. Keep the original calendars intact or identify the change as a new experiment. Retain [credits and terms](../SOURCES.md). Cite the exact commit, the relevant providers and the protocol used. Contributor rights must cover the code or data you propose.
