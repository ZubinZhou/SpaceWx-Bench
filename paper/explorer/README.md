# Rebuild the offline warning explorer

From the root of a matching checkout, use Python 3.11 and NumPy 2.2.6. The output filename must be unused.

~~~sh
python paper/explorer/make.py replay-local.html
~~~

Open the resulting file in a browser. All forecasts, cutoffs, target values, reference cases and the English and Chinese interface are embedded. The page works offline. Select a year and roster, then use a built-in example or enter zero-based bulletin IDs. The same missing set is applied to the two leads and every service. For each service compare score, rank, timely detections, false episodes and false hours, then inspect individual events. The fixed validation choice is Linear.

[Choice.html](../Choice.html) is the ready-to-use version. On GitHub download the file and open it locally. It replays particular lists. Minimum file counts and bounds come from the separate [exact search](../../experiments/choice/README.md) and [five-roster checks](../../experiments/development/ridge/README.md). Source attribution, archive dates and reuse terms are in the [study credits](../../experiments/choice/CREDIT.md).
