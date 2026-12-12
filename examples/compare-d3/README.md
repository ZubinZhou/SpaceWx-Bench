# Compare two partial D3 submissions

Run the [Solar Orbiter replay example](../c5-solo/README.md) to create the extracted kit and scored reference panel. From the repository root, run the comparison with that environment.

```sh
python -B benchmark/compare.py --kit .replay/solar-orbiter-run/kit --run .replay/solar-orbiter-run --task psp-to-solo --a examples/compare-d3/a.csv --b examples/compare-d3/b.csv --fallback registered-reference --out .replay/d3-comparison.json
```

The two CSVs use invented prediction values on registered issues. They illustrate distinct missingness patterns. A issues six forecasts and B issues five of 443 eligible forecasts. The release has 381 targets with observations. Both methods issue on four cases, two of which have observations. The paired forecast metric uses those two observed cases. The paired fallback metric uses all 381 observed targets. The two QC sensitivity intervals use their respective 4-case joint-issuance and 443-case full-policy scopes. Both model errors for an unobserved target use the same hypothetical speed.

The JSON reports A minus B. A negative error difference favors A on the named scope. The sample forecasts illustrate file format and coverage accounting. [Comparison contract](../../benchmark/README.md#compare-two-models)

## Run the 24/48/72-hour example

Use the same onboarding replay and its `downloaded-inputs` source cache. The example forecasts below are invented values on the genuine registered Solar Orbiter grid. Both use the same three-column submission format as above.

```sh
python -B benchmark/build_d3_horizons.py --kit .replay/solar-orbiter-run/kit --run .replay/solar-orbiter-run --data .replay/solar-orbiter-run/downloaded-inputs --out .replay/d3-horizons
python -B benchmark/compare.py --kit .replay/solar-orbiter-run/kit --run .replay/solar-orbiter-run --task psp-to-solo --d3-horizons .replay/d3-horizons --a examples/compare-d3/multi-a.csv --b examples/compare-d3/multi-b.csv --fallback registered-reference --out .replay/d3-comparison-24-48-72.json
```

The Solar Orbiter registry has 1,329 eligible forecasts across three leads. Both methods issue on four common rows, one with an observed target and three sharing one unknown target. The independent-row forecast interval crosses zero. The shared-target forecast interval collapses because the contributions that depend on the shared unknown speed cancel. The full-roster fallback interval answers a separate question. [Multi-horizon comparison contract](../../benchmark/README.md#d3-multi-horizon-comparison)
