# Rebuild the numbers in the paper

Use the same [Python 3.11 environment](VERIFY.md) and `.replay/audit` from a completed 75-table run. Use a fresh output directory each time. Run these examples from the checkout root. Replace `python` with the Python executable in that environment.

For the corresponding PDFs see [rebuild the figures](FIGURES.md). The figure scripts use their own environment.

## Six main tables and three appendix tables

Save the [Overleaf ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/paper) under `.replay/` with its original name.

```sh
python -B reproduce/check_tables.py --run .replay/audit --out .replay/tables --follow-ups --paper .replay/SpaceWx-Bench-KDD-2027-Overleaf.zip
```

This step needs no Internet or TeX installation. It checks 66 rows, counting each D3 direction separately. The two event counts require the options below. The new directory includes a re-evaluation of the archived submissions, the [backup study](../experiments/dst-history/decision/backup/README.md) and an exact [orbit sensitivity](../experiments/time-transfer/orbit-mix/README.md) summary. The latter is checked by its hash and is outside the 66 rows.

With `--follow-ups` the backup analysis refits ten annual models and verifies them in a second implementation. If the original data and reference tables are held separately from the replay, provide `--inputs PATH` and `--expected PATH` as in the original run. For a quick check omit `--follow-ups` to skip both sensitivity studies and reconstruct 54 rows.

Omit `--paper` to reconstruct the rows without checking a manuscript. Inspect `tables.json` for `matched` (checked against TeX) or `rebuilt` (no ZIP), the exact cells, source table names and the list of event counts skipped. The checker parses the supplied draft's table layout. It does not execute any LaTeX, check running text or validate unrelated appendices.

| Rows | Where the numbers come from |
| --- | --- |
| 4 task directions in the overview | Dataset catalog, reconstructed schedules, training folds and represented test orbits |
| 9 policy comparisons | `study/summary.csv`, with signs and changes paired across the same draws |
| 4 comparisons of distinct methods | `study/summary.csv` and the observed issuance cells in `study/comparisons.json` |
| 4 archived submissions | Re-evaluates the public v1.1.0 predictions on both calendars via [archive transfer](../experiments/archive-transfer/README.md), including the old-roster fallback. These aggregates go to `archive/transfer.csv`. |
| 6 temporal comparisons | Wind and Dst historical summaries plus `transfer/scores.csv` |
| 5 rows of feasible rankings | The 100 main rows of `transfer/joint-winners.csv`, grouped by panel, plus the total |
| 12 historical decision rows | `decision/summary.csv` for the three evaluation periods |
| 12 backup comparisons | `backup/summary.csv` covering four backup rules in each period, with `--follow-ups` |
| 10 rows for the fitting example | The nine splits in `fitted/checks.json`, plus the total |

Negative differences favor the first named method. Round **after** computing the difference. For D3 take the square root after pooling equally weighted orbit MSEs. The printed signs and interval endpoints are compared directly with the TeX cells.

## Include the two event cohorts

These historical cohorts have their own eligibility rules. Each command below operates on a versioned [public release](../ARTIFACTS.json). The release keys `c3-events` and `c4-events` denote SEP and CME. They are unrelated to the continuous dataset D3. The script checks package hashes before extraction. Use the same CPU environment. No additional packages are needed.

```sh
python -B reproduce/fetch_release.py c3-events --extract .replay/sep
python -B .replay/sep/fetch.py --which clear --cache .replay/sep/cache
python -B .replay/sep/replay.py --cache .replay/sep/cache --out .replay/sep/results
python -B reproduce/fetch_release.py c4-events --extract .replay/cme
python -B .replay/cme/fetch.py --data .replay/cme/downloads
python -B .replay/cme/replay.py --data .replay/cme/downloads --out .replay/cme/results
python -B reproduce/check_tables.py --run .replay/audit --out .replay/all-tables --follow-ups --paper .replay/SpaceWx-Bench-KDD-2027-Overleaf.zip --sep .replay/sep/results/summary.json --cme .replay/cme/results/summary.json
```

* **SEP.** Three pinned NASA CLEAR series rebuild the labels, eligibility and three GOES fits. The 830 historical NOAA probabilities and image forecasts are frozen. Only 616 days pass the quiet-history and observation requirements, with 21 scorable new events. The counts do not depend on re-downloading the NOAA bulletins.
* **CME.** The event replay can inspect later versions of DONKI. The paper checker requires all 81 registered response hashes and the same forecast stream. All 58 events were observed shocks, 39 are timing pairs and 16 qualify for an update. No false-alarm rate follows from this roster.

To verify the NOAA probabilities against the archived bulletins as well, fetch 830 small files and rerun the SEP scorer with `--require-noaa`. If access to NOAA differs across machines, use the same pinned script on a machine with access. Copy the `rsga` subdirectory to the receiving cache and keep the directory structure intact. Every input is checked again when it is read. Keep provider files local.

```sh
python -B .replay/sep/fetch.py --which noaa --workers 2 --cache .replay/sep/cache
python -B .replay/sep/replay.py --cache .replay/sep/cache --require-noaa --out .replay/sep/bulletins
```

If the release host is unreachable but you have the registered ZIP, use `--source PATH` with `fetch_release.py`. Use absolute script paths if the event kit cannot import its sibling `fetch.py`. The [source terms](../SOURCES.md) and the two kits' READMEs cover limitations and credits.

## Test the table reader

After the full check with both event summaries and `--follow-ups`, run the optional regression test on the same ZIP.

```sh
python -B reproduce/check_table_reader.py --paper .replay/SpaceWx-Bench-KDD-2027-Overleaf.zip --tables .replay/all-tables/tables.json --out .replay/all-tables/reader.json
```

The reader must reject 506 one-character edits to numeric entries or signs and accept a change in spacing. These are checks for transcription errors in the specified rows. A successful run cannot establish that a method, label, sentence or scientific conclusion is correct.
