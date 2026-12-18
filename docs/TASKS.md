# Task registry

The identifiers below separate shared-outage evaluations, forecast development and external checks. They do not designate independent datasets. Join records only within the same schedule and calendar hash.

| Code | Shared-outage evaluation | Stored key | Reference comparison | Exposure |
|---|---|---|---|---|
| T1 | Geomagnetic warnings, Kp ≥ 5 | KP | Timely event hits, 24 and 48 h leads | 9,648 calls, 64 and 40 events |
| T2 | Solar flare warnings, X1+ | D5 | One hit per UTC day, three eligible updates | 605 scheduled days, 598 verified, 22 positives |
| T3 | Solar radio flux, F10.7 | D6 | MAE at 21, 45 and 69 h | 981 complete issues, 2,943 forecasts |

T1 and T2 share some versions of the same NOAA product. T3 uses a distinct daily report. T1 and T2 cover partial 2025 and 2026 windows. T3 pools targets from January 2024 through September 2026. See [file coverage](../experiments/unified/scope/out/coverage.csv).

## Commands and compatibility

Run the [numbered core](../experiments/unified/README.md) with Python 3.11 and NumPy 2.2.6. Use a fresh folder for each run.

~~~sh
python benchmark.py core --out numbered
python benchmark.py demo T2 --out example
~~~

T1 and T3 use the KP and D6 calculations. T2 uses entrant-matched training for its learned references. D5 selects the broader development fit. Both use the same calendar. The core table has explicit code and fit columns. Reports preserve the stored keys and record the fit protocol. The matrix and all commands retain the development fit. The paper uses the matched T2 fit. See the [time-block study](../experiments/unified/time/README.md) for the 366 pair, score and window combinations. The [multi-score study](../experiments/unified/scope/README.md) expands T1 from six to eleven services and evaluates additional references separately.

## Development and external checks

| Code | Forecast development | Stored key for the development CLI |
|---|---|---|
| D1 | Wind magnetic field magnitude | D1 |
| D2 | Geomagnetic indices and disturbance targets | D2 |
| D3 | PSP and Solar Orbiter radial wind transfer | D3 |
| D4 | Bulletin Kp by target bin and day | D4 |
| D5 | Flare probability updates | D5 |
| D6 | Radio flux by target and lead | D6 |
| D7 | Joint Kp probability development | KP |

D7 is a display identifier. Use KP in the development CLI. The [13 development splits](../experiments/development/manifest.csv) have different eligibility and call counts from T1–T3. For example D7 has 9,664 test calls before T1 pairs both leads. See [development cards](DATASETS.md).

| Code | External check | Source |
|---|---|---|
| E1 | Daily peak load | NYISO |
| E2 | Cyclone intensity and first threshold crossing | NHC, eastern Pacific |

See [external annual tests](../experiments/reliability/README.md) and [storm coverage](../experiments/unified/transfer/out/ep_coverage.csv). These checks have their own lead structures and entry rules. They do not contribute to T1–T3 counts.
