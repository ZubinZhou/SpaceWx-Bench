# SpaceWx-Bench · Read and check the paper offline

Start with the PDF in `companions/increment/paper/`. The Overleaf source ZIP beside it includes the figures and tables. The article is a research draft. Its author metadata is pending.

Check the outer ZIP's SHA-256 on the [paper page](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/paper) before running code. Extract only this ZIP to a short writable path. Run the following commands from the extracted folder with CPython 3.11 on Windows x64 or Linux x86-64. Each output path must be new.

## 1. Trace the claims with the Python standard library

```sh
python -IBS check.py audit
```

Look for `audit/complete.json`. This command needs no installation or provider download. It verifies the draft and input hashes, rebuilds 19 external table files, checks selected claims and tests 17 deliberate changes. `audit/trace/rows.json` locates 836 source rows. `audit/trace/passed.json` includes 152 explicitly checked field values as a count. These are targeted checks. Interpretations and the completeness of the literature review require human judgment.

## 2. Recompute scores and try the chronological entry point

Activate a fresh virtual environment. Only installation needs access to the appropriate wheels. All checks run locally on CPU.

```sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r requirements.txt
python -B check.py offline --mode replay
```

This repeats the audit, checks 33 CSVs, rebuilds the ten conditional tables and runs the simple chronological entry on 6,024 cases across both arms. Open `offline/complete.json`. In `offline/run/replay/base/scores/storm`, see `risks.csv` for completeness and era differences. For the value of the second input see `offline/run/replay/second/scores.csv`. For radio flux inspect `offline/run/replay/base/scores/radio/identity.csv` and `offline/run/revisions/breakdown.csv`. The latter varies only the forecast number in a fitted model.

To try your own trusted one-case predictor, copy `offline/stream/predict.py` to `my_model.py`, edit it and run

```sh
python -B offline/stream/stream.py offline/run/replay mine --model my_model.py
```

The stream withholds later test rows until a prediction is returned. It provides no operating-system isolation. See the [protocol and examples](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ed2595ef466cc03c2fab6e33ce18bce2069d6163/reproduce/radio_stream).

## 3. Optional radio refit

```sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r refit.txt
python -B check.py trained --mode refit
```

This also refits D6, tests a standalone model and checks 24,096 chronological predictions against the reference. Inspect `trained/complete.json`, `trained/run/complete.json` and `trained/trial/complete.json`. An interrupted run does not produce the top-level completion record.

## Scope

D2 replay uses archived losses and sufficient statistics. Rebuilding the original tree comparison requires [separate versioned OMNI2 inputs](https://github.com/ZubinZhou/SpaceWx-Bench/blob/ed2595ef466cc03c2fab6e33ce18bce2069d6163/reproduce/COVERAGE.md). The D6 clock is reconstructed from dated archives. Neither exercise observes actual delivery. The two new studies use previously inspected periods.

The manifest records the source and materials commits used for the analyses. The Paired ZIP entry refers to an identical member inside the Review ZIP. The checker restores it in the new output directory. For attribution and use conditions see `LICENSE`, `SOURCES.md`, `docs/UPDATE-SOURCES.md` and the included source notes. Data providers retain their rights. Relative paths in the original notes refer to the [full source tree](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ed2595ef466cc03c2fab6e33ce18bce2069d6163).
