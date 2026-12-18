# Image-only Surya baseline

[Appendix H and Table 11](../../../paper/SpaceWx-Bench-KDD-2027-preview.pdf) compare different information sources on matched calls. The frozen image encoder receives two 13-channel images one hour apart. The only input to the supervised readout is the 1,280-dimensional spatial mean of the final layer. No scalar or bulletin features enter that readout.

From this directory, run `python table.py` with the standard library to regenerate the table from [paired summaries](scores.csv). [Coverage](coverage.csv) and [training counts](fits.csv) describe the available subsets. The reproduction check verifies released aggregates. Full fitting requires upstream data and cached encoder outputs.

| Task | Eligibility | Comparator |
|---|---|---|
| D1 | 63 verified Wind calls, 2023–2024 test folds | Full-input ridge, RMSE in nT |
| D2 | 922 verified Dst calls, 2023–2024 test folds | Full-input ridge, RMSE in nT |
| D5 | 43 validation days in 2024 with 7 X1+ peaks, third header update | Latest visible outlook, Brier loss |

## Reading the data

The D5 test schedule contains 605 days. None has a qualifying cached image pair. Its labels are hidden in the export. Zero in labels_in_export means hidden, not zero events. Training uses 58 image-covered days with one positive. The reference falls back to 12/354 on 13 validation days without a bulletin. On the other 30 days, Surya scores 0.12954 and the outlook 0.11325. D5 results here do not enter the development leaderboard or R2 service ranking.

Each fold uses the latest eligible pair from 125 cached pairs. Both frames must have complete quality checks and conservative observation support before issue. Column h limits the nominal age of the second frame in hours. All matched NetCDF products were generated after the corresponding decision. This is an observation-time reconstruction. At most 72 hours is the main comparison. The 6 and 24 hour checks restrict evaluation while retaining the fitted models. Image coverage ends in November 2024.

The readout uses 16 principal components fitted on distinct training pairs and standardization on training rows. The penalty for image ridge is 1. D5 uses logistic regression with C=0.1 and no class weights. Test pairs never enter the fit. Loss and baseline use the same calls. Delta is Surya minus the reference. Negative values favor Surya. Columns low and high report the 2.5 and 97.5 percentiles of 2,000 paired resamples of occupied 28-day target blocks within years. Anchor columns repeat the check by image pair. Rule denotes persistence on D1 and D2 and the outlook on D5. Constant uses the mean of image-covered training labels.

## Sources

Credit NASA/IBM [Surya 1.0](https://huggingface.co/nasa-ibm-ai4science/Surya-1.0/tree/5cc4b5386d5f78fda3896b1389589d4e173bf212), NASA/SDO and the AIA and HMI teams for [core-SDO](https://huggingface.co/datasets/nasa-ibm-ai4science/core-sdo). See the [provider terms](../../../SOURCES.md). The [manifest](input_manifest.json) identifies the 250 source frames and associated feature hashes. No images, model weights or target series are included.
