# A new submission from forecast-time inputs

This example runs one small forecasting rule on all four calendar targets. It requires no fitting, project credentials or pretrained weights. The fixed [protocol](protocol.md) specifies the data vintage and comparisons. The author team rehearsed the external-user workflow. This is a reproducibility test on known historical data.

## Run from the source checkout

Follow the [calendar guide](../../reproduce/CALENDAR.md) to build and check a fresh calendar. Then run all three commands with the same Python 3.11 environment. Use new output paths.

```sh
python -B examples/calendar-external/submit.py --run .replay/calendar --out .replay/median
python -B examples/calendar-external/isolate.py --run .replay/calendar --submissions .replay/median --out .replay/isolation.json
python -B examples/calendar-external/score.py --run .replay/calendar --submissions .replay/median --out .replay/median-scores
```

To run the example outside a checkout, keep the three scripts together and add `--root PATH_TO_CHECKOUT` to all commands. The original scoring interface was tested at [commit c5aa3e2](https://github.com/ZubinZhou/SpaceWx-Bench/tree/c5aa3e28ef6a3db74ebe78888345c9d0e9a98f30). That commit predates these example files.

## Inputs and decisions

Use six hourly slots at lags seven through two. Predict the median if at least three observations are valid. Omit the row otherwise. A missing latest hour does not itself force an abstention. Use Wind field magnitude in nT for D1, Dst in nT for D2 and local radial proton speed in km/s for D3. A row's target UTC is checked against the 72 h lead on D1 and the 24 h leads on D2 and D3.

The submission stage reads four empty UTC templates from `benchmark/origins` and only these files under the run directory.

- `input-grid/d1/features.csv`
- `dst-grid/inputs/features_warmup.csv` and `dst-grid/inputs/features.csv`
- `input-grid/d3/solo-features.csv` and `input-grid/d3/psp-features.csv`

The numerical predictor receives six values or explicit missing entries. It never sees target values, event labels, official forecasts or evaluation ledgers. The adapter verifies the D2 source clock and the D1/D3 lag positions. At every scheduled time, the rolling six-slot view released up to the allowed hour must equal the same six slots selected from the complete feature stream. This includes abstentions.

The audit changes all later values through a lazy view, together with mock targets and event fields. Both perturbations must preserve every decision. For a negative control, the same median rule is deliberately advanced by six hours and must react to the perturbations. These checks cover this feature projection and predictor. They cannot establish upstream real-time receipt, rule out preprocessing errors or certify the provenance of arbitrary submitted CSVs.

## Outputs

The first command writes `checks.json` with per-task counts and hashes, plus four CSVs containing only issued forecasts. The optional second command repeats inference in a temporary features-only directory. The clean CSV must match byte for byte. The check then inserts unreadable files at scoring-table locations and overwrites future feature values after the midpoint of each task. Earlier forecasts and abstentions must remain unchanged and later predictions must respond. The third command verifies each CSV, supplies the partial flag on abstentions and invokes the public single-submission scorer. See `summary.csv` and the four JSON reports in the score directory.

A is the example. B is the strict reference on each calendar. Negative RMSE gaps favor A. Common scores use measured dates where both models issue. Policy scores use all measured dates with the same fallback on both sides. The standard Wind fallback uses the latest field, then the training mean. Dst uses persistence and D3 uses 400 km/s. D3 gives equal weight to represented target orbits. Do not combine the four task scores.
