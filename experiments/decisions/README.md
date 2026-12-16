# Which forecast updates would you keep?

**Try a forecast** · [Read the findings](RESULTS.md) · [Design before new contrasts](PLAN.md) · [Six tasks and data access](START.md)

This supplement to the 31-page review edition uses already inspected historical records. It adds a model exercise, a paired test of two storm definitions and a decision audit for missing solar bulletins. It does not replace the article or any earlier release.

## Run one model on real records

Download the [offline kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/decisions/SpaceWx-Bench-Decisions.zip). Extract into a new folder. All commands below start there. Use CPython 3.11. The participant exercise needs only the standard library. No account, GPU, upstream data download or installation is needed.

~~~sh
python -IBS experiments/decisions/participant.py reference demo
~~~

**Your job.** For the three-hour interval starting 24, 48 or 72 hours after issue, predict the probability of a geomagnetic disturbance reaching Kp 5. The model receives a historical classifier probability and, if available at that deadline, a bulletin for the **same interval**. Compare complete schedules first. Restricting evaluation to bulletin matches changes the question.

1. Inspect the first row in `demo/views/header/24/test.csv`. On 1 February 2025 at 00 UTC, the native model gives 0.102123. The 31 January 12:30 bulletin supplies Kp 9 thirds, or 3, below 5. Equal blending gives 0.051062. The next day's verification is withheld until scoring.
2. Replace **only** `predict(row)` in [participant.py](participant.py). Return a probability from zero to one. Without a bulletin the example keeps the native probability. To try a different weight, change the return expression to `0.8 * native + 0.2 * int(int(row["kp_thirds"]) >= 15)` and rerun with a new output path. This is an illustration, not a recommended setting.
3. Use only the supplied row at inference. Train separately for each clock and lead on 2023–24 rows only, then freeze parameters by 1 February 2025 00 UTC. Never read later rows, test labels, other clocks or evaluation files as features. The combination stays fixed while base forecasts follow their annual schedule. Both later periods are already public. Do not select on either period.
4. Inspect `demo/frozen.json`. The runner hashes the code, feature manifest and all four ordered submissions before opening test outcomes. The public scorer checks keys and probabilities. It cannot enforce what arbitrary participant code reads. Keep your model, training record and hashes.
5. Compare `demo/comparison.csv` with the [reference run](results/comparison.csv). Lower Brier loss is better. The four columns are native probability, your blend, a matched classifier-only calibration and the published joint calibration. The last two have the same calibration support and missing-bulletin fallback. Each service folder also has log loss and average precision. Empty matched groups at 72 h are undefined.

The three clocks rely on the bulletin header, an additional archive modification stamp, or a WMO stamp. None measures actual receipt. See the [schema and split rules](https://github.com/ZubinZhou/SpaceWx-Bench/tree/1a4ba45298b13eb20ceb88d9c392a89249a0b784/experiments/replication). In a source checkout use `python -IBS reproduce/get_updates.py reference --bulletins --revision 8e7d46d2a1659a3a41af0ee192456c1d4a569f26` before the participant example.

## Recompute the entire supplement

Use an unedited copy of the offline kit and a new CPython 3.11 environment on Windows or Linux x86-64. Install the two pinned wheels. For offline installation add `--no-index --find-links WHEELS` with the matching wheels already downloaded.

~~~sh
python -m pip install --require-hashes --only-binary=:all: --no-deps -r experiments/refresh/requirements.txt
python -IB experiments/decisions/check.py fresh
~~~

The runner verifies the manifest, regenerates the participant example and negative controls, resamples the D2 block data and solves D6 in forward and reverse time. See `fresh/receipt.json`. Logistic probabilities may differ at machine precision across platforms. The native and blend predictions, non-logistic tables and issue manifest must match. The four service comparisons must agree within 1e-12. Use a separate output directory for every run.

**Source recovery.** D2 uses published block sums and new aggregate loss differences. [reduce_events.py](reduce_events.py) and [audit_events.py](audit_events.py) document how to rebuild them in a full source checkout with privately held pinned OMNI2 files, previous sealed predictions and 96 model outputs. Both accept the cache, earlier reference, new fits folder and private array path, in that order. Then run `events.py reduce PRIVATE.npy` with an empty data destination. The offline kit excludes private observations and case-level D2 predictions. D6 uses the original record archive. Neither replay retrains base predictors or establishes real-time performance.

Keep the [source terms](START.md#credit-and-scope) with downstream copies.
