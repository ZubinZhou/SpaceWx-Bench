# Space Weather Forecast Benchmark

Evaluate forecasts on matched historical issues. The benchmark counts eligible issues, predictions issued, targets observed, and cases usable for paired comparison. It reports both the matched error and the effect of a predeclared fallback policy. The archived core release is AlphaSolar-Bench v1.1.0.

| Task | Target and lead | Eligible / verifiable | Reference |
|---|---|---:|---|
| C1 | Wind magnetic-field magnitude, +72 h | 491 / 491 | Wind-only Ridge |
| C2 | Kyoto Dst, +24 h | 8,055 / 8,055 | Scalar gradient-boosted tree |
| C5 Solar Orbiter | Local radial proton speed, +24 h | 443 / 381 | Autoregression fit on PSP |
| C5 PSP | Local radial proton speed, +24 h | 268 / 224 | Autoregression fit on Solar Orbiter |

## Reproduce the registered evaluation

The repository contains scoring, fitting and acquisition code. The archived packages supply registered rosters, frozen forecast outputs and exact dependencies for reproduction. The downloader verifies the SHA-256 of each immutable package. Observation and third-party weight retrieval follows the manifests in those packages. [Artifact registry](ARTIFACTS.json) · [Source terms](SOURCES.md)

```sh
python tools/fetch_release.py core
```

On Windows x64, use Python 3.9 to launch reproduction and provide the paths of Python 3.9 and 3.11. The command builds isolated environments and uses a clean working directory. Replace `PY39` and `PY311` with the corresponding executables.

```sh
PY39 -B online/public_reproduce.py --kit .replay/artifacts/AlphaSolar-Bench-v1.1.0.zip --python39 PY39 --python311 PY311 --work .replay/run
```

The run writes the 26 paired comparisons to `.replay/run/replay/main.csv`. The produced `kit` includes the scoring entry point and input templates. [Reproduction guide](online/README.md) · [Published checks and scores](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/tree/3236245f4a8993cec14ebafa350dd997f4122d08/online)

## Score a new submission

Use the registered issue and target times in `core/origins/`. Submit one finite prediction per issued case in `issue_utc,target_utc,prediction` format. Run the scorer from the verified kit with the output directory of the registered replay. Use the environment built under `run/env/plot` as `PLOT`. Add `--partial` when an input gap prevents issuance.

```sh
PLOT -B .replay/run/kit/benchmark.py score --task c5-solo --run .replay/run/replay --csv submission.csv --out .replay/score.json
```

For a small Python 3.11 example that generates forecasts from public Solar Orbiter data and compares full versus partial submission, start with the C5 example. [Submission contract](core/README.md) · [C5 example](examples/c5-solo/README.md)

## Additional experiments

| Experiment | Entry point |
|---|---|
| Independent Dst +1 h coverage check on MagNet | [Protocol and executable replay](companions/magnet/README.md) |
| C1 original images and mean-flat images | [C1 control](companions/c1-spatial-control/README.md) |
| C1 and C2 observed forecast gaps, comparison masks and routing | [Coverage analysis](missingness/README.md) · [Fixed fallback](fallback/README.md) |
| C5 incomplete input histories and unobserved verifying targets | [Input gaps](c5-input-gaps/README.md) · [Missing truth](c5-missing-truth/README.md) |
| Surya representation and fold-specific readouts | [Surya replay](surya/README.md) |
| C3 energetic-proton event evaluation | `python tools/fetch_release.py c3-events --extract .replay/c3` |
| C4 CME arrival evaluation | `python tools/fetch_release.py c4-events --extract .replay/c4` |

The main tasks use archived data and registered clock rules. The event studies use their own protocols and denominators. [Archived forecast catalog](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/tree/3236245f4a8993cec14ebafa350dd997f4122d08/data) · [Earlier release](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/tree/v1.1.0)

## Citation

The project code is MIT licensed. Cite the benchmark and the providers associated with each data product or checkpoint. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
