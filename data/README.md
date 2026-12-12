# Forecast data

Download [the registered issue and target times](origins.csv.gz), [frozen study forecasts](forecasts.csv.gz) and [the row counts by task and model](counts.json). Both tables are UTF-8 CSV compressed with gzip. The issue table contains every eligible public issue. The forecast table contains study-generated model outputs with task, method, issue time, target time, forecast value and unit. A missing model row denotes an absent submission. Use the registered comparison sets and the task's evaluator when scoring.

The table includes eight C1/C2 study arms and five C5 forecasts per direction, copied from their public files. Scalar references, observations and verification labels can be reconstructed from source using the [online recipe](../online/README.md). Keep local observation caches and model weights in the working directory. The C3 and C4 releases in releases/ contain their event-specific origin lists, forecast products and source manifests. The [provider credits](../SOURCES.md) describe the observation and model terms.

From the repository root, recreate these convenience tables in a new directory.

    python data/build_data_catalog.py --core core --out regenerated-data
