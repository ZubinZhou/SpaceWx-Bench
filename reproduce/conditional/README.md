# What does the current forecast add?

[Download the paper replay](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/conditional/SpaceWx-Bench-Conditional.zip) · [Numerical results](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/conditional) · [Delay study](arrival.md) · [Forecast tasks](https://github.com/ZubinZhou/SpaceWx-Bench/tree/5bab268e549e43200d859f7eda7a390184861538/experiments/increment)

The package keeps the [earlier D2 and D6 results](https://github.com/ZubinZhou/SpaceWx-Bench/tree/d22deb823841dd496344d43f27dcfadd5e22a246/companions/increment) intact. It includes the original increment ZIP as one file and adds a test of sensitivity to heterogeneous delivery times. It does not require a Git clone, service account, raw observations, recent NASA archive or a GPU. Exact reproduction from raw observations is a separate task requiring specific data versions.

## Replay in a clean directory

Check the ZIP digest against the numerical results page. Unpack the outer archive into a short path. Leave the inner ZIP unchanged. From that folder in a clean x86-64 CPython 3.11 environment, install the hash-pinned wheels and run

~~~sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r requirements.txt
python -B conditional.py run
~~~

The first command needs a wheel source. The second runs offline with NumPy 2.2.6. Use a new output directory for every run. For a full refit of the D6 linear models and a second solver, install from `refit.txt` instead, then use `python -B conditional.py trained --refit`. A D2 historical replay here starts from frozen sufficient statistics.

* `run/complete.json` records the final checks. `run/scores/verified.json` gives input hashes by reference, table counts and any byte differences in the inner replay. The extended checks require the original 56-contrast table and all 12 new files to match exactly. Compare numerical and byte-level failures separately.
* `run/source/experiments/increment/README.md` explains source attribution, cutoffs, timing, models, training folds, interval families, adversarial checks and model entry. To try a separate forecast implementation, run `python -B run/source/experiments/increment/demonstrate.py run/scores/views example`. The example does not require network access or a training library.
* `run/paper` contains eight LaTeX tables with `queries.json` tracing cells to source rows. To generate the same tables and two vector figures with Matplotlib 3.9.4 use `python -B elements.py run/scores run/delivery illustrated`. Rendering is optional. PDF encodings may vary with plotting libraries.
* `run/delivery` gives estimates, timing envelopes, strict ranking reversals and examples. `run/test_limits.log` summarizes exhaustive synthetic checks.
* The installation and examples use the extracted bundle. In the source repository, supply the original ZIP with `--zip` to `conditional.py` and install from `experiments/increment/requirements.txt`. To reconstruct the outer package, run `python -B bundle.py SpaceWx-Bench-Increments.zip paper.zip` in this directory. Verify uncompressed file hashes if ZIP encodings differ.

## Interpreting the delivery results

Give each eligible Report of Solar-Geophysical Activity its own delay up to the specified cap. Apply it to the whole file, including earlier guidance used in a later input. Keep fitted coefficients fixed. Because decision days are 24 hours apart and the delay cap is at most three hours, a file can change availability at only one decision date. Enumerating feasible choices on each date and summing their extrema gives sharp bounds for each reported difference of mean absolute errors (MAE). Delay a chosen file by the cap to realize its removal, leave other delays at zero. To find the fewest files for strict reversal, keep the best adverse change at each cost per date, then combine dates. Outcomes enter only this sensitivity analysis. Nobody gets to choose a prediction using the answer.

- `bounds.csv` gives aggregate MAE gaps in solar flux units. Negative favors the first predictor. Blank thresholds mean the specified change cannot be attained within three hours. `first_nonstrict` allows a tie and `first_strict` requires a reversal. The two `uniform` columns apply the same delay to every report. `files_first` and `files_cap` count delayed files at the first strict threshold and at 10,800 seconds.
- `changes.csv` contains all thresholds and fixed reporting caps. `removable` counts ambiguous files on the schedule, including files irrelevant to some contrasts. `independent_lower` and `independent_upper` relax the common file constraint across leads. They can overstate the attainable range.
- `examples.csv` gives one set of files for each strict reversal at each requested cap. The minimum set need not be unique. `older.csv` gives the three prediction panels after losing only the earlier report at the affected decision. `check_limits.py` reconstructs historical inputs and predictions separately and verifies each witness with sorted daily changes. `test_limits.py` exercises small schedules where sorting one action per date may fail.
- `all_H`, `all_G` and `all_S` pool each model's own improvement across three leads. `all_P` and `all_Q` substitute the no-prior versions H and G at 69 hours. `all_f` uses the prediction versus its accompanying observation. All six use 3,012 forecasts at 1,006 decision dates. The 56 single-lead comparisons each use 1,004 scheduled targets.

These are hypothetical changes to eligibility on an already observed calendar. A reversal set depends on the realized losses. It does not estimate the probability of delays, the merits of a deployment, or the response of a refitted service. Conditions on arrival, group composition and the model are essential to the interpretation. All analyses in this extension were conducted after inspecting historical results. No new test dates are introduced.

## Sources and use

MIT applies to software. Keep the provider terms and acknowledgments in the inner release. D2 draws on NASA SPDF OMNI2, the contributing instrument teams and Kyoto WDC Dst. D6 uses observed Penticton flux and NOAA SWPC records held at NCEI and IEM. Cite the original products, the project and the precise archive when reporting results. These historical comparisons are unsuited to autonomous warnings.
