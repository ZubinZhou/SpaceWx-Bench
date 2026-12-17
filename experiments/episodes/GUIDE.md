# Audit a forecast with shared inputs

If one batch is missing, remove it everywhere it is used. Compare total loss on the same schedule, with the original backup order. This works for demand, weather, operations or any other single stream with a fixed reference and ordered alternatives. Use the small standalone archive to work without space-weather files.

## Start in the extracted folder

Open **Start_here.ipynb** with an existing Jupyter kernel, or use the commands below. The example contains five synthetic daily releases and two leads. Each batch serves both leads. Nine of ten outcomes are known. The commands write new files, so choose fresh names on a repeat run. A Python 3.11 environment with NumPy is sufficient for the command line.

```sh
python -m pip install --require-hashes -r requirements.txt
python portable.py example --cap 2 --segments 1 --html one.html
python portable.py example --cap 2 --segments 2 --html two.html --out two.json
python check_portable.py
```

A normal issue saves 2 units of mean absolute error (MAE) on average. With two consecutive losses allowed the minimum saving is +0.222. Splitting the same budget between batches 1 and 4 costs 0.667 relative to the reference. The last target has no measurement. Its decision still counts in coverage.

## Map your data

Copy the headers in [example](example). Use UTF-8, decimal numbers and ISO 8601 timestamps with a time zone. For each series choose one comparable target definition and unit. Normalize identifiers across horizons and convert local calendar boundaries explicitly, including daylight saving changes.

| File and row | Fields | Meaning |
|---|---|---|
| schedule.csv, one required decision | key, issue, target, lead, reference, fallback | Unique key and unique issue–target pair. Target is the start of verification and follows issue. Lead is a group label. Reference and terminal fallback are fixed predictions available by issue. |
| options.csv, zero or more rows per key | key, rank, report, scheduled, available, prediction | Rank from 1 without gaps. First surviving option wins. Reuse report IDs and both times across keys, even if predictions differ. Both times must be at or before issue. Use one version per scheduled timestamp. |
| truth.csv, one row per known target | target, observed | Omit unknown outcomes. A target shared across leads has one label. Extra and duplicate targets are rejected. Each lead needs at least one verified decision. |

A key with no options uses its fallback. This interface cannot infer how you trained, whether you suppressed failed cases, when a reference or fallback actually arrived or whether a row was visible at issue. Freeze the complete schedule, input provenance, candidate order, loss, comparison margin and stress budget before reading the evaluation outcomes. Do not estimate receipt times from later revisions. The two-file seal catches edits only. It provides no trusted timestamp. Keep the original seal separately.

```sh
python portable.py example --seal
python portable.py example --cap 2 --segments 1 --loss mae --mode pooled --threshold 0 --pin 7d548cf1eeedb665909754b7a02aa714e4b54c131682a4b88686ecc66f6f6cc6
```

The example pin covers LF line endings. For your files use the first command's output. Use `brier` for probabilities with binary outcomes and `mse` for squared error. Brier scores here are unscaled. Use `equal` for equal weight on each verified lead mean and `pooled` for equal weight per verified decision. Changing the weighting can change the decision.

## Interpret the output

* A pass requires **strictly** positive excess over the chosen threshold. The numerator uses per-use differences rounded to the nearest 0.00000001, ties to even. The denominator includes weighting. Use the exact ratio near a tie. Reference and candidate columns show unrounded mean losses.
* The budget and run count are upper limits. The calendar contains all versions listed under options, including backup-only versions and versions used solely by unverified rows. Neighbors on this list need not be close in elapsed time. Use the Python functions in [outages.py](outages.py) for explicit cuts between slots.
* Separate worst masks give a lower bound. The sum of singleton damages can err either way. Replaying its chosen mask exactly yields an upper bound. The report shows whether these two bounds resolve the question. It always computes the common optimum too. A displayed witness is one optimizer among possible ties.
* The normal-gain intervals use 5,000 paired resamples of nonempty 28- or 56-day blocks from the first scored issue, with partial tails. Fewer than eight blocks or fewer than 4,950 valid draws suppress an interval. This is a descriptive check for a fixed comparison. No correction across user queries or model selection is provided.
* Worst-case degradation on a fixed archive says nothing about outage frequency. The solver rejects excessive state size or integer range. See [the applicability condition](INTERVALS.md). A changing feature computed from several earlier reports, feedback, concurrent feeds, revised outcomes and a reference exposed to the same outage may need an explicit joint loss model. Do not force those into independent backups. For an example see the D6 comparison in the research package.

Run [check_small.py](check_small.py) and [check_intervals.py](check_intervals.py) for exhaustive small cases and two solver checks. No telemetry or network connection is used during scoring.
