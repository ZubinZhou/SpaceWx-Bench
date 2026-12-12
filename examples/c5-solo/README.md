# Submit a Solar Orbiter forecast from public data

This example predicts local radial solar-wind speed 24 hours ahead on AlphaSolar-Bench v1.1.0 task `c5-solo`. It takes the median of valid Solar Orbiter speeds in the registered hourly window from issue minus 25 hours through issue minus two hours. The rule uses no fitted parameters. A second submission applies the same rule only when all 24 observations are available, to show how the scorer handles partial coverage. This is a historical replay using the benchmark's archive timing proxy.

## Run in a new directory

Use Python 3.11 and network access to PyPI, GitHub, NASA SPDF and JPL Horizons. Run from the repository root in an isolated Python environment.

```sh
python reproduce/fetch_release.py core
python -m pip install -r examples/c5-solo/requirements.txt
python -B examples/c5-solo/onboard.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --run .replay/solar-orbiter-run
```

The runner verifies the ZIP, then uses the release's C5 downloader to validate 14 annual files and two ephemeris vector tables. When the registered source files are already available, add `--cache DIRECTORY` to reuse them with the same checks. The provider filenames and digests are in `c5/core/results/receipts.json` inside the ZIP. [Release and observation credits](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/tree/a97dd4cff3f97086f24f1f705c979948cc85e176)

`median.csv` and `median-complete-history.csv` contain newly generated predictions in the three-column submission format. They are written before the scoring panel is rebuilt. `score.json` and `score-complete-history.json` contain the four counts, the orbit-weighted RMSE, the matched PSP-trained autoregressive reference, and a 95% interval from paired orbit resampling. The partial submission still uses the full eligible denominator, while the reference RMSE uses its matched issues. `receipt.json` records versions and output digests. If a stage fails, consult its `.log` file and use a fresh output directory after resolving the cause.

| Submission | Eligible | Issued | Eligible with truth | Paired | Median RMSE | Matched reference RMSE |
|---|---:|---:|---:|---:|---:|---:|
| All registered inputs | 443 | 443 | 381 | 381 | 114.174 km/s | 95.251 km/s |
| Complete input windows | 443 | 363 | 381 | 304 | 109.473 km/s | 90.972 km/s |

The two submissions give identical forecasts wherever they overlap. The forecast rule and its reference both have lower RMSEs on the complete-window cases. The paired differences are +18.923 and +18.501 km/s, respectively. See [acceptance.json](acceptance.json) for the clean-run checks and output hashes.

## Score your own method

Replace the example's prediction rule with your own and write `issue_utc,target_utc,prediction` using the registered issue and target timestamps and units of km/s. If an input window is unavailable, omit its row and add `--partial` to the score command. The SHA-256 of the matched origins identifies the exact comparison set.

```sh
python -B .replay/solar-orbiter-run/kit/benchmark.py score --task c5-solo --run .replay/solar-orbiter-run --csv my-forecasts.csv --out .replay/my-score.json
```

Report all four counts with any error difference. The methods may have different matched issues when you compare separate `--partial` submissions. [Scoring contract](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/core/README.md)
