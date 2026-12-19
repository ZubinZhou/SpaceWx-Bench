# Does the score change because of the rows or the values?

[Run the table checks](check.py) with standard Python. [Forecast coverage](dst.csv) · [Three-field substitution](substitute.csv) · [Paired intervals](uncertainty.csv) · [Edition replay](latency.csv)

**What the comparison measures.** [SuryaBench](https://github.com/NASA-IMPACT/SuryaBench/blob/ce8b841bb999a7a917bcc004cd17a57ca2109b81/solarwind/README.md) curates background solar wind. For our 24-hour Dst forecast we ask how much the apparent model advantage changes if we require all 24 hours of that series. This requirement belongs to our downstream test. The external task predicts wind speed. We make no claim about its leaderboard or the causes of individual gaps.

1. Keep every D2 issue in 2023 and 2024 whose history ends within the published test span. On 5,841 calls the ridge RMSE minus LightGBM RMSE is 0.610 nT. Requiring the external history at UTC lags 25 through 2 retains 4,353 calls and 28 of 65 targets with Dst at or below −100 nT. With the same forecasts the gap becomes 0.007 nT. Most of the change occurs in 2024. [Annual and pooled results](dst.csv)
2. On those 4,353 calls, substitute released speed, density and GSM Bz while retaining Dst, total field and fitted models. Either RMSE changes by less than 0.0001 nT. [Common values](fields.csv) · [Exploratory equal-count sampling within month and issue hour](thinning.csv). The latter breaks dependence and serves only as a descriptive control.
3. Repeat the sample check on the external wind speed target, using a separate historical speed model. [Annual results](speed.csv) · [Row offsets](clock.csv). The release calendar is retrospective. Missingness may depend on later information.
4. Give the [WeatherBench-X latency selector](https://weatherbench-x.readthedocs.io/en/latest/how_to/forecast_latency.html) target-specific editions and a printed-time gate. Repeating selection after each removal reproduces 21,557 links, including 12,539 alternatives. [Shared bulletin deletions by model pair](pairs.csv). The column both counts deletions affecting both R1 alert outcomes and R2 daily alerts. both_backup changes the R1 contrast to ordered backups versus direct fallback after removal. Each scenario removes a single file.

## Reproduce

Use a clean working directory outside the checkout. Set CODE to the absolute path of this external folder. Use Python 3.11 with NumPy 2.2.6. Outputs go to external-results in the working directory. Fetch checks [pinned source hashes](sources.json) and requires network access unless the files are cached. The wind tables are from [NASA-IMPACT](https://huggingface.co/datasets/nasa-impact/Surya-bench-solarwind/tree/20547a25cbd3aaa359e9cda18be913b94c225e7b), CC BY 4.0 per the data card. WeatherBench-X uses Apache 2.0. Review downloaded code before importing it.

~~~sh
python "$CODE/check.py"
python "$CODE/fetch.py" --speed-only
python "$CODE/solar.py" --speed-only
~~~

The last command fits ridge with penalty 0.001 on train only. It uses a 24-hour history, two hours of delay, a 24-hour forecast horizon, training means and missingness indicators. Persistence uses the most recent valid hour or the training mean. Each split starts after 49 hours to avoid crossing boundaries. Intervals use 2,000 paired draws of 28-day blocks within issue years for Dst and target years for wind speed.

For bulletin replay add xarray 2025.1.2, pandas 2.2.3, absl-py and scipy 1.15.3. The selector alone is called, with zero fixed delay. Our adapter handles target coverage and printed time.

~~~sh
python "$CODE/fetch.py"
python "$CODE/replay.py"
~~~

For Dst, work in a [prepared model workspace](../../atlas/models/README.md) with the verified D2 grid and folds under local/D2 and LightGBM 4.6.0. Use the current checkout for the following scripts. Fetch in this workspace too. The refit checks all four aggregate RMSEs against the original [matrix](../matrix.csv) before filtering. Set OPENBLAS_NUM_THREADS=1. Substitution refits the full tree deterministically and checks the original outputs before changing any values.

~~~sh
python "$CODE/fetch.py" --speed-only
python "$CODE/../code/factorial.py" D2
python "$CODE/solar.py"
python "$CODE/control.py"
~~~

The timing and model checks use previously studied periods. Substitution and matched thinning were added after inspecting the initial selection results.
