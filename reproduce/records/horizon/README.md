# SpaceWx-Bench · Which lead matters?

One forecast release can change the error at several lead times. Keeping separate leaderboards can hide whether those losses occur on the same dates. This historical study asks which uses of a forecast still benefit when some releases go missing.

[Offline study, about 9 MB](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/horizon/SpaceWx-Bench-Horizons.zip) · [Results](RESULTS.md) · [Proof and example](THEORY.md) · [Score your own service](SCORING.md) · [Files](FILES.md) · [Rights](RIGHTS.md)

## A two-minute check

Download the study and extract it into a short, new path. The source listing on `main` omits the three ZIP inputs. The standalone study contains them. All commands here start beside `check.py` in the extracted study. No network or account is needed once the study and optional dependency are available.

1. Open `Weights.html` in a browser. All data and calculations are local. Start with the recent US archive, complete triples and at most 98 missing reports. The three weights start at 3, 1 and 1. The direction rule guarantees an improvement if reports return by the next decision. Under permanent loss one feasible set of dates refutes the guarantee. Open that set.
2. Choose **2 ∶ 1 ∶ 1**. Both tests now pass. Try the verified calendar, which keeps 1,004 scored targets per lead and has a different exposure. Each colored region was computed over the entire triangle of weights.
3. For a second check with only CPython 3.11 run `python -IBS check.py`. This checks file integrity, regenerates the summary and viewer, and replays one exact tie using the original records. Extract the 28 checked files with `python -IBS check.py --extract tables`. Neither command reruns the optimization.

## Recompute the study

Use a fresh CPython 3.11 environment on Windows x64 or Linux x86-64. Run the second and third commands with that environment's interpreter. The only external package is NumPy. The requirements file accepts the two tested wheels by hash. With a downloaded wheel one can add `--no-index --find-links WHEELS` to the install.

```sh
python -m venv env
python -m pip install --only-binary=:all: --no-deps --require-hashes -r requirements.txt
python -IB check.py --replay new-run
```

For example the interpreter on Windows is `env\Scripts\python.exe` and on Linux it is `env/bin/python`. Choose a new output directory. The CPU replay takes minutes. It checks the selections before matching to later outcomes, recomputes the comparisons, tests all exact boundaries by a second algorithm, enumerates small cases, tests an independent submission and rebuilds the viewer. The last line prints the SHA-256 of `verified.json`. It must match `expected.json`. Numerical replay starts with versioned issued forecasts and dated observation records. [Source restoration](RIGHTS.md) explains the separate upstream steps and limits on recovering older versions.

## What a pass means

For this calendar, this loss function, these backups and this budget, every admissible missing set still gives a strictly positive gain at the specified weights. A tie fails. Improving on average does not imply improving at every lead. Users can supply a minimum improvement in the original physical units. This study does not estimate outage probabilities, measure subscriber receipt or recommend operational action.

[Design and known findings](DESIGN.md) · [Later illustrations](NOTES.md) · [Selection and clocks](METHODS.md) · [Original benchmark](https://github.com/ZubinZhou/SpaceWx-Bench)

Contains BMRS data © Elexon Limited copyright and database right 2026. Retain [credit](CREDIT.txt), [terms](RIGHTS.md) and the source notices. SpaceWx-Bench, scientific use. Belgian records come from [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/).
