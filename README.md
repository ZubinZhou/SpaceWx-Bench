# Space Weather Forecast Benchmark

Space Weather Forecast Benchmark evaluates solar-wind, geomagnetic and event forecasts at fixed historical issue times. The continuous tasks cover magnetic-field magnitude, geomagnetic Dst and spacecraft-local wind speed. The event protocols cover solar energetic protons and coronal mass ejection arrivals. Models submit dated forecasts. Each evaluation reports coverage and compares methods on common issues. The versioned software artifacts and frozen input manifests use the AlphaSolar-Bench project identifier.

| Task | Evaluation target | Registered public issues | Scoring reference |
|---|---|---:|---|
| C1 | Wind magnetic-field magnitude, +72 h | 491 | Wind-only Ridge |
| C2 | Kyoto Dst, +24 h | 8,055 | Scalar gradient-boosted tree |
| C5 | Solar Orbiter local radial proton speed, +24 h | 443 issued, 381 verifiable | Autoregression fit on PSP |
| C5 | PSP local radial proton speed, +24 h | 268 issued, 224 verifiable | Autoregression fit on Solar Orbiter |

## Reproduce the continuous tasks

Download the [forecast data and issue roster](data/README.md) to examine the registered outputs. Verify or extend the experiment with the following reproduction command.

On Windows x64, install Python 3.9 and 3.11. Replace PY39 and PY311 with their absolute executable paths. From the repository root, choose a new directory called work-run or provide an absolute path. Public downloads and dependency installation require network access.

    PY39 -B online/public_reproduce.py --kit releases/AlphaSolar-Bench-v1.1.0.zip --python39 PY39 --python311 PY311 --work work-run

The paper table and numeric checks are written under work-run/replay. To score another model, fill the corresponding template in work-run/kit/origins. Explicitly request partial scoring if some inputs were unavailable. See the [core protocol](core/README.md), the [online replay guide](online/README.md) and the [registered scores](online/main.csv).

## Follow-up experiments

| Experiment | Starting point |
|---|---|
| C5 missing verification targets and possible changes in model ranking | [Analysis protocol, code and results](c5-missing-truth/README.md) |
| C1 prospective pilot, withdrawn before its first issue | [Withdrawal notice and archived protocol](prospective/c1-v1/README.md) |
| Rebuild the two C1 frozen image encoders, Wind readouts and spatial control | [Reproduction package](companions/c1-spatial-control/README.md) · [coverage counts](companions/c1-spatial-control/coverage/denominators.csv) |
| Compare actual missing forecasts with random masks and masks matched on issue-time conditions | [Protocol, commands and results](missingness/README.md) |
| Compare full and incomplete local spacecraft histories using orbit-weighted errors | [Input-gap experiment](c5-input-gaps/README.md) |
| Evaluate all issues with a scalar reference when a Surya forecast is unavailable | [Routing rule and scores](fallback/README.md) |
| Rebuild the study's Surya representation and readouts | [Surya reconstruction](surya/README.md) · [end-to-end verification](surya-receipts/end_to_end_acceptance.json) · [source timing](surya-receipts/source_timing.json) |
| Examine the influence of shared training/test image pairs | [Audit code](audit/anchor_reuse.py) · [registered comparisons](audit/anchor_reuse.json) |
| Reproduce the fixed C3 proton-event cohort and the C4 CME-arrival cohort | [C3 archive](releases/AlphaSolar-Bench-C3-public-replay-v0.1.zip) · [C4 archive](releases/AlphaSolar-C4-public-replay-v0.1.zip) |

The core package rebuilds labels and scalar references from the observation archives and scores the supplied study forecasts. The C5 model-generation recipe is documented under [C5](core/c5/README.md). C1 and C2 Surya use a frozen backbone and fold-specific readouts. Forecast tasks inherit historical version and time-availability assumptions. External data access and source revisions can affect future reproduction.

## Citation and source terms

Project code is MIT licensed. Credit the software and the providers whose observations or model weights you use. [License](LICENSE) · [Citation](CITATION.cff) · [Provider terms and credits](SOURCES.md)
