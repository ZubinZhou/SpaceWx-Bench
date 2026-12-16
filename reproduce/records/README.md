# Records needed to evaluate a forecast update

**[Small offline archive](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/SpaceWx-Bench-Records.zip)** · [Source](../../experiments/records/README.md) · [Model interface](../../experiments/records/TOOL.md) · [Results](../../experiments/records/RESULTS.md) · [Independent calculation counts](audit.json)

This focused study tests published release histories on the five solar radio panels and one external demand forecast archive. It adds no ranked task or model to the six-task benchmark. No network is needed after obtaining the kit and any dependencies.

From the main checkout, with CPython 3.11, retrieve a copy checked by byte count and SHA-256, then run a standard-library check.

```sh
python -IBS reproduce/records/get_records.py records
python -IBS records/quick.py
```

With an existing download add `--archive SpaceWx-Bench-Records.zip` to the first command. For a full numerical run install the pinned dependencies into a fresh environment, then invoke `python -IB records/run.py new-output`. Leave all inputs in the new kit directory. This command reconstructs candidate histories from the dated series, freezes all model choices, evaluates held-out quarters and verifies the results with separate algorithms. It also checks the entire GB curve from the generic interface.

The same historical data were checked on Windows and Linux within this project. [Cross-system receipt](verified.json). See the [chronology](../../experiments/records/README.md#what-was-fixed-when), [source-specific rights](../../experiments/records/RIGHTS.md) and [earlier six-task version](../transfer/history/README.md). The stress scenarios do not measure actual outages.

Contains BMRS data © Elexon Limited copyright and database right 2026. [Licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Preserve this requirement on redistribution. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/).
