# SpaceWx-Bench · What Must a Forecast Archive Keep?

**These instructions start in the extracted [complete kit](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/paper/SpaceWx-Bench-KDD.zip).** The main checkout contains the example and source, but omits numerical inputs. [Other ways to start](README.md)

An update can become tomorrow's backup. If two reports are missing, a table of present and previous forecasts may no longer tell you which service did better. The records let you ask this question on a fixed calendar, using a declared recovery rule. They also let you verify when a much smaller table suffices.

Read the **root** [article](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/records/paper/SpaceWx-Bench-KDD-2027-preview.pdf) or open [Explore.html](../../../experiments/records/Explore.html) locally. Try varying the budget under both recovery rules. Then [use your own predictions](ARCHIVE.md) or [trace each result](EVIDENCE.md). [Editable source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Release guide and receipts](https://github.com/ZubinZhou/SpaceWx-Bench/tree/main/reproduce/records/paper) · [Credit and reuse](CREDIT.txt)

## Without the large replay

From this unzipped folder run `python -IBS try_archive.py --plan-only` with Python 3.11. It identifies an omitted forecast with no outcomes. Drop the flag to enumerate all 8,192 named loss sets for a single decision. The two versions agree on every worst score, yet 1,024 specific sets give different answers. None of these sets is a sample of actual outages. Read [the question](QUESTION.md) and [the calculation](EXAMPLE.md). The same commands work in `reproduce/records/paper` of a main source checkout without downloading either numerical archive.

## Reproduce one decision

Unzip to a short writable path. Use CPython 3.11, a fresh output directory for each command and the directory containing this file as the working directory. The fast check needs only the standard library.

```sh
python -IBS check.py demo --mode quick
```

* **Two missed releases.** The GB peak for 9 April 2022 was 31,714 MW. From the 7 April decision, permanently lose 6 and 7 April. The exposed 5 April forecast beats the earlier service by 82 MW of absolute error. A constructed history that changes just this omitted forecast loses 198 MW instead. The average effect of this edit on the same two missing dates is only 0.064 MW across 4,371 verified sparse uses. Both aggregate gains remain positive. Both versions agree in every single-loss test. See `demo/example/trace.json` and [the commands](ARCHIVE.md).
* **One shared set of 146 dates.** On leads 2 to 12 every use retains a published forecast. With reports available by tomorrow the mean saving is 19.1781 MW, with permanent loss it is −4.9415 MW. These dates are adverse choices made after scoring. They do not measure an outage rate.
* **Grouped deletion.** [When does deleting test dates suffice?](BASELINE.md) On the GB schedule the crossing for next-day recovery is exactly the one from deleting whole dates. The check computes the grouped gains again from the forecast and verification files. It retains all [18 calendar results](deletion.json). All forecasts keep their original deadlines.
* **Solar flux.** The fast path checks sets on either side of each permanent-loss crossing. It checks that the losses occur on those sets. Full numerical mode also verifies optimality. None of the six fixed rates changes the solar direction decision across the three recovery calculations.

## Reproduce the comparisons

**Offline audit.** This includes the example, original six-task checks, held-out selection calendars, new-model examples, source identities, retained tables and manuscript checks. It uses stored fits, interval tables and other retained results. It needs CPython 3.11 with its standard SQLite library (3.25 or newer).

```sh
python -IBS check.py out
```

**Numerical replay.** Use a clean x86-64 Linux or Windows environment. CPython 3.11.14 is the reference interpreter. Install the two pinned wheels. The replay then works offline without a GPU. Allow about 4 GB for the installation and outputs. For a local wheel directory add `--no-index --find-links DIR` to the install command.

```sh
python -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
.venv/bin/python -IB check.py rerun --mode replay
```

On Windows substitute `.venv\Scripts\python.exe` for `.venv/bin/python`. On a machine with the system IANA database add `--zoneinfo` to check the local settlement calendar independently. Use `-IB` for this mode so NumPy and threadpoolctl are available.

Replay also checks all budgets on the sparse calendar in [the one-entry comparison](worked.json). It verifies 49 record-study files and rechecks the earlier transfer and model studies through their original drivers. Compare `complete.json` in each output root with the [published receipts](https://github.com/ZubinZhou/SpaceWx-Bench/tree/main/reproduce/records/paper). Machine details are separate in `machine.json`. No numerical command downloads observations. Do not substitute new input versions for a mismatching file.

## What is in the bundle?

* [SpaceWx-Bench-Records.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/96a8e81bdc0a6ae4d51ddf6e6b40171264c2cac8/companions/records/SpaceWx-Bench-Records.zip) contains the study of five solar panels and a single external transfer to GB electricity demand. Its `DESIGN.md`, `CORRECTIONS.md`, `FOLLOWUP.md` and `TIME.md` distinguish original and exploratory results. The electric forecast study is outside the six space-weather tasks.
* [Six-tasks.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip) is the entire earlier archive at [its original revision](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip). Its own previous paper, sources, instructions, fixes and tests remain intact. Only its outer filename differs. The current article is at the root. Earlier article and release numbers refer to those earlier editions.
* [MANIFEST.json](MANIFEST.json) covers the root files other than itself. For the tiny April example, the calendar, releases and truth CSVs are rows of the full public adapter output. The counterfactual is generated in the example folder. Original records remain unchanged. [Program licence](LICENSE) and [provider notices](CREDIT.txt) apply separately.

The audit does not refit all historical models from observations. Some raw versions are restricted or may no longer be available. The detailed [D2 refit path](https://github.com/ZubinZhou/SpaceWx-Bench/blob/ed2595ef466cc03c2fab6e33ce18bce2069d6163/reproduce/COVERAGE.md) explains which versions and tests are required. All papers and records describe retrospective research. The data contain no logs of subscriber receipt. No alerts or operational actions should be issued on these tests.

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the credit and link, including in adaptations, and require the same attribution and onward requirement in further sublicences. SpaceWx-Bench, scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, [archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalog](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Preserve source notices in both components.
