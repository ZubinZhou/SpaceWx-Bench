# Does the decision transfer across archives?

[Download the study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/transfer/SpaceWx-Bench-Transfer.zip) · [Offline viewer](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/transfer/Explore.html) · [Tables](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/transfer/Transfer-tables.zip) · [Study guide](https://github.com/ZubinZhou/SpaceWx-Bench/tree/main/experiments/transfer) · [Results](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/experiments/transfer/RESULTS.md) · [Use your model](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/experiments/transfer/ADAPTER.md)

The update follows the bulletin when it continues the recent trend. A fixed forecast is evaluated against the most recent reading on a daily schedule with a common backup. Some rates of unavailable reports make the decision depend on preserving the links between forecasts in one bulletin. Each of five panels exhibits this behavior. No single percentage reproduces it in more than two. The linkage matters for a specified service, with identifiable counterexamples and limits.

In a separate same-deadline comparison, four dates account for most of the observed gain difference when the current US bulletin is replaced by two other products. The source archive and version choices affect both coverage and values. Actual receipt is unknown.

## Run locally

Extract `SpaceWx-Bench-Transfer.zip`. From `transfer/`, use `python -IBS quick.py fresh` for the reference counts. The full historical replay needs the hash-locked packages in `requirements.txt` and `python -IB run.py new-output`. Both use CPython 3.11. The full run verifies 153 content identities. The audit reads no live feed. View `Explore.html` after downloading it or regenerate it from this replay.

The same software is in `main/experiments/transfer`, with numerical inputs in `full-materials/companions/transfer/data`. The Belgian fields are scientific-use data from [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/) and [its forecast table](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). [Provider conditions and credits](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/experiments/transfer/SOURCES.md) apply. Keep the project name and source URLs with copies.

The [preceding US models](https://github.com/ZubinZhou/SpaceWx-Bench/blob/8d108f01b985c4949d6e6893e41e4f21548d6e35/reproduce/action/README.md) and their original results remain available.
