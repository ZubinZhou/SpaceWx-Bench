# Send D6 decisions to a model one at a time

[Small entry ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/stream/SpaceWx-Bench-Stream.zip) · [Reference checks](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/stream) · [Run the offline Review package](https://github.com/ZubinZhou/SpaceWx-Bench/tree/7573e2ded08104d03e2849aa134712f36c739511/reproduce/radio_entry)

A year of unlabelled test features is convenient for batch prediction. It also makes it possible to accidentally use tomorrow's reading in today's normalizer. This optional adapter sends one eligible training set, then issues one test row at a time and waits for its prediction. It uses the published folds, two input conditions, fallback and scorer.

## Try the example

Run `python -B review.py work` in the extracted [Review package](https://github.com/ZubinZhou/SpaceWx-Bench/raw/943b90ae038f7f91d4cb06e3cb4e1b4c5c3dbf2f/companions/increment/revisions/SpaceWx-Bench-Review.zip) as described in its guide. Extract the entry ZIP alongside `work` into a directory named `stream`. Keep the same CPython 3.11 environment. In the parent directory run

```sh
python -IBS stream/test_stream.py
python -B stream/stream.py work/replay trial
```

Check `trial/complete.json`. The model processes 6,024 rows across nine annual lead splits and two arms. Its 21 h MAE change is +0.235 sfu, so this particular rule gets worse. Its 45 h and 69 h changes are −0.283 and −1.153 sfu. The script compares predictions and scores with the no-fit example. The cutoffs reported here use the latest eligible input. The file example uses the deadline. For a base without earlier forecasts, append `--history-only` and use another output directory.

## Enter a predictor

Copy `stream/predict.py` to `mine.py`. Change the `fit(task,train)` function. It returns a function of one observation row. Standardize with the supplied training examples only. Fit without fetching any other file. The demonstration works with the standard library alone. For a custom model use packages installed in your virtual environment. Run trusted code only.

```sh
python -B stream/stream.py work/replay experiment --model mine.py
```

The official scores, uncertainty intervals and per-file hashes are in `experiment/entrant/results`. The driver writes `experiment/seal.json` before scoring. A new experiment requires a fresh output directory. The worker has 300 seconds per split and arm by default. Use `--timeout SECONDS` to adjust it.

### Worker contract

The driver launches a fresh isolated Python interpreter with an empty working directory for each lead, year and arm. It passes no test paths or future schedule to the worker. Use one JSON object per line over standard input and output. Flush every answer. Send logging to standard error.

1. Read `{"task":{...},"train":[...]}`. Task fields are `arm`, `older` and the exclusive `cutoff`. A training label has `target_utc < label_release < cutoff`. Reply `{"ready":true}`.
2. Read one current row. The key is a list of three strings in the order `target_utc,lead,decision_utc`. Row fields in both messages are strings. The current observation is `x`. The extra column in the plus arm is `step`, the forecast minus `x`. The previous observations and permitted older forecasts are differences from `x` with missingness indicators. Both arms see `pair`. When it is `0` return exactly `x`. Sibling forecasts are withheld.
3. Reply with exactly `key`, `as_of_utc` and a finite numeric `prediction` in sfu. Report an input cutoff between `latest_release` and `decision_utc` inclusive. A line must be shorter than 2,048 characters. The driver writes predictions to twelve decimal places for the existing scorer. Read the next row only after replying. Exit on end of input.

Example response for the 21 h plus arm with earlier forecasts on 1 January 2024 UTC

```json
{"key":["2024-01-02T20:00:00Z","21","2024-01-01T23:00:00Z"],"as_of_utc":"2024-01-01T22:00:59Z","prediction":139.0}
```

## Validate the trained reference

The optional `python -B stream/stream.py work/replay trained --ridge-check` fits the four earlier ridge designs. It checks all 72 prediction file hashes, score files and interval files against the earlier batch submission. The solver and expected digests are supplied. Each year restarts from its own eligible training history. Outcomes may enter later training sets only after release. The worker cannot learn from a test label returned by the driver because the driver never sends one.

The clock test uses all 4,107 archived keys and both histories. It verifies that dropping unoffered fields leaves the latest input time reconstructible. The synthetic check tests request and response order plus 18 error conditions. The interface reduces accidental look-ahead. It is not a security boundary. It cannot prevent code from accessing other files, opening a network connection or memorizing public outcomes. All comparisons are historical.
