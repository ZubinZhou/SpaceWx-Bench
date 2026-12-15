# SpaceWx-Bench · What Does a Forecast Update Add?

Read the PDF at the root of this package. [Version guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/transfer/history/README.md) · [Claims and test coverage](EVIDENCE.md) · [Sources and conditions](SOURCES.md)

## First try the decision

Open `Explore.html` locally. With the 2013–September 2026 Belgian reports and the direction rule selected, consider a service that could miss 250 reports. File identities show a guaranteed reduction of 0.0492 solar flux units in mean absolute error. With month alone, rearranging the same paired losses can give a loss of 0.0012. Set the rate to 5%. Now the decision agrees. Try another period or the alternative US products below the plot.

The experiment tests a *hypothetical* failure budget. It cannot establish the frequency of outages or which versions users actually received.

## Can a late report affect a later forecast?

Both US controls admit a late file once it becomes available for a later decision. The older 1996–2012 intake already excluded reports outside the stated window. Both Belgian periods use only reports meeting their original cutoff. In a follow-up, all five pooled comparisons retain a gap under either common history convention. Only 27 of 48 full years show a gap under both. The [two definitions and results](HISTORY.md) include an example from 2015 and the six years that switch. The earlier study and its pre-score seal are unchanged.

## Audit or replay

Extract the complete archive to a short, writable path. Use an empty destination, allow about 3 GB for working files, and run from the extracted root. Use fresh output directories for every command. Machine-independent receipts and system information are kept separate.

**Offline audit** with CPython 3.11 and its standard SQLite library (3.25 or newer), with no installed packages

```sh
python -IBS check.py out
```

This verifies the manifest, regenerates primary thresholds and a dated data-quality example, runs a separate model for all five archives, checks the preceding results, and checks manuscript claims against the published tables. It also compares the eligibility dates under two clocks in the Belgian archive, without using labels. See [the clock check](CLOCKS.md). The audit uses stored fitted estimates and interval tables. Both modes also compare 122,346 forecast rows from two independent implementations of the [history check](HISTORY.md). See `out/history/summary.csv` and `out/history/years.csv`. Inspect `out/complete.json`, `out/claims.json` and `out/entry/compared.json`. The original US model example and D2 choices can be explored at `out/action/Start-here.html`.

**Numerical replay** in a clean CPython 3.11 environment on Windows or Linux x86-64

```sh
python -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
.venv/bin/python -IB check.py rerun --mode replay
```

On Windows replace `.venv/bin/python` with `.venv\Scripts\python.exe`. The reference environments use CPython 3.11.14. Installation needs access to the wheels. For a local wheelhouse use `--no-index --find-links DIR`. The checks use only packaged historical evidence and one CPU thread per numerical library. No GPU, provider account or live observations are needed.

Numerical mode additionally reissues all fixed-rule forecasts and product alternatives, calculates erasing curves, repeats block inference and calendar perturbations, checks independent implementations, and runs the earlier US model refits. Replay also removes post-deadline rows in every decision window of the primary transfer study and verifies the [time check](ASOF.md). Compare the hash of `rerun/complete.json` against the release record. Upstream refits that require original restricted observations are outside this package. See [what is replayed](EVIDENCE.md).

## Replace the model

After the audit, use the following example. The scorer does not load participant code. Replace only the middle command, preserving the roster order and supplying an estimate in sfu. Never use a later row or the verification series to generate an estimate.

```sh
python -IBS out/transfer/participate.py export B13 inputs.csv
python -IBS new_model.py inputs.csv mine.csv
python -IBS out/transfer/participate.py score B13 mine.csv mine
```

This midpoint model should return first counts of 466 and 410 on the complete Belgian reports. The separate example in [the adapter guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/ADAPTER.md) implements the direction rule, giving 292 and 250. Both use the current reading as the reference. Public labels preclude blind enforcement of model provenance.

## Work on a different problem

The original generic checker is in `out/us-kit/` after the audit. Supply one file per row, one gain per column and a group restricting which columns could be matched. Loss differences must become zero on fallback. Run the example from the root of this package.

```sh
python -IBS out/us-kit/matching.py out/us-kit/two-reports.csv -k 1 --witness example.csv --profile profile.json
python -IBS out/us-kit/verify_matching.py out/us-kit/two-reports.csv example.csv -k 1 --profile profile.json
```

This checks that keeping the row identities gives a worst mean gain of +0.5, while anonymous columns permit −0.5. If a missed bulletin exposes another issue, use the [reselection scorer](https://github.com/ZubinZhou/SpaceWx-Bench/blob/60614884e08838d7b5464dcede03fc1e8ec22a2f/experiments/audit/PARTICIPANT.md) for the bulletin tasks.

## Provenance

`US-and-six-task-evidence.zip` is an intact historical component. Its own paper and instructions describe that earlier version. The outer PDF, sources, manifest and instructions here describe the current edition. Preserve the [provider notices](SOURCES.md) including [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/) and the [ROB forecast table](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core).
