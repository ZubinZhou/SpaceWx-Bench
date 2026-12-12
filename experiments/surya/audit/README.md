# Repeated Surya image inputs in the AlphaSolar-Bench folds

A Surya image input consists of the native core-SDO frames at the anchor UTC and one hour earlier. Each frame contains 13 channels at 4096 × 4096. The feature extractor averages last-layer tokens over space. The C1 or C2 Ridge head also receives each issue's own recent scalar window. Different issue times can therefore have identical image features and different scalar inputs.

## Repeated anchors and test image age

|Task / test year|Training issues / distinct anchors|Test issues / distinct anchors|Shared anchors|Affected test issues|Test age median [min, max], hours|
|---|---:|---:|---:|---:|---:|
|C1 2023|765 / 55|154 / 13|0|0|612 [216, 1,104]|
|C1 2024|916 / 67|154 / 12|0|0|696 [240, 1,536]|
|C1 2025|1,071 / 79|38 / 1|1|38|2,616 [1,632, 3,840]|
|C2 2023|13,195 / 83|2,690 / 18|0|0|630 [192, 1,122]|
|C2 2024|15,876 / 100|2,645 / 16|0|0|705 [213, 1,557]|
|C2 2025|18,511 / 116|723 / 1|1|723|2,739 [1,560, 3,885]|

The same two-image input at 2024-10-28 00:00 UTC accounts for all 2025 test forecasts in both tasks. That fold's training origins use this image 12 times in C1 and 192 times in C2. Image ages are measured from the latest nominal frame to each issue. The 2023 and 2024 folds contain multiple distinct test anchors, with zero anchor intersection with their own training inputs. [Fold-level counts](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/audit/anchor_reuse.json)

## Matched forecasts after excluding shared anchors

For each fold, discard every test issue whose two-frame anchor appears among the training issues in the same fold. Retain the original predictions, labels, reference and registered uncertainty protocol. Match the reference to the surviving issues using the public scoring entry point. This sensitivity uses historical forecasts at their original issues.

|Task and reference|Matched issues|Surya + scalars RMSE, nT|Reference RMSE, nT|Difference, nT [95% paired interval]|
|---|---:|---:|---:|---:|
|C1, Wind-only Ridge|308|4.1100|4.0323|+0.0778 [−0.1101, +0.2611]|
|C2, scalar tree|5,335|21.8817|21.3338|+0.5479 [+0.1975, +0.9475]|

The exclusions remove all 2025 test issues. The sensitivity changes both image reuse and calendar coverage. The original differences were +0.0537 and +0.5028 nT on 346 and 6,058 matched issues. The C1 27-day interval includes zero in both cohorts. The C2 28-day interval is positive in both cohorts. Each interval describes the individual comparison.

## Reproduce the sensitivity

Use the package's plotting Python with NumPy. CORE is the extracted v1.1.0 package. SURYA contains the external Surya kit's input_manifest.json and folds.json.gz. REPLAY is the directory produced by the public core reproduction.

    PLOTPY -B anchor_reuse.py --core CORE --surya SURYA --replay REPLAY --out new_anchor_reuse.json

The script checks that the native filenames resolve to the exact −60 and 0 minute offsets and that every tested anchor is registered. It verifies the roster against the study-generated forecasts in REPLAY, then applies the released task scorer to the reduced CSV. The JSON file gives the matched-issue digests, input-manifest digests and full per-fold details. [Code](anchor_reuse.py)

## Input clocks and transformations

Independent checks of the earlier source records matched the candidate's train and test rosters. The clocks for all 26 underlying channel observations in each matched test pair precede the associated issue. The recorded underlying FITS production dates also precede these issues. For these 346 C1 and 6,058 C2 issues, the current S3 product versions were posted **after** the corresponding issue. The clocks support historical archive replay. The stored Surya per-channel scaling constants came with the official model artifacts. Their available statistics do not establish which individual dates contributed to estimation. The downstream StandardScaler, PCA and Ridge are fitted anew within each registered training fold. [Clock and readout checks](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/audit/clock_and_readout.json)

A sensitivity cohort with images absent from the corresponding downstream training fold can still share physical solar conditions across tasks or have appeared during foundation-model pretraining. The 2025 shared anchor concerns an **input representation**. Training origins, verifying labels and test origins have different roles and obey the registered chronological cutoffs.

The two readouts were independently refitted using 116 checksum-verified historical features in the newly installed public C1/C2 environments. The maximum per-issue differences from the frozen forecasts were 8.46 × 10⁻¹³ and 3.07 × 10⁻¹² nT, respectively. In the current readout, six negative tests rejected altered feature values, object hashes, extractor identifiers, weights, anchors and precision tags. Only training targets enter the readout fit. Verification targets enter the scorer after the script serializes the forecasts. These results apply to the project's frozen Surya representation and its PCA–Ridge readout. [Feature and target-use checks](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/audit/strict_checks.json)

The final v0.1 archive was independently unpacked. Its declared dependency list includes the upstream model imports used on the inference path, including timm and einops. Each CPU entry-point option in the README matched its command-line parser. A second readout fit from the final archive produced the same predictions. This particular check used previously computed image vectors and freshly acquired scalar inputs. [Final ZIP verification](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/audit/final_zip_check.json)

## Normalization precision

The official source archive, configuration and 13-channel scalers were retrieved again from their pinned public code and model revisions. The official StandardScaler loads its coefficients as float32 and computes a signed logarithm followed by standardization. The project's registered extractor uses the same formulas with float64 intermediate arrays, then casts to float32. For nine synthetic float32 inputs per channel, 51 of 117 normalized values differed in their final float32 representation. The largest difference was 0.00003052 normalized units. The artificial AIA94 input 10,000 gave 324.0845947 and 324.0846252. Downstream forecast error was evaluated using the historical extraction convention. [Pinned sources](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/audit/model_sources.json) · [Synthetic test](https://github.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench/blob/3236245f4a8993cec14ebafa350dd997f4122d08/audit/scaler_probe.json) · [Probe code](scaler_probe.py)

    C2PY -B scaler_probe.py --code JOB/code/official-source.zip --scalers JOB/code/scalers.yaml --out new_scaler_probe.json
