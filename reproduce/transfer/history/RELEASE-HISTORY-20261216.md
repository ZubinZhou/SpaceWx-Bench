# SpaceWx-Bench · How late reports enter later decisions

**What Does a Forecast Update Add?** · Historical transfer revision of 16 December 2026

[Manuscript](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [LaTeX project](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Complete offline ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip) · [Detailed results](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/README.md) · [Guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/README.md) · [Source terms](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/SOURCES.md)

The six-task research draft now states precisely when an earlier report can inform a later forecast. It checks two rules on unchanged historical records and adds the earlier decision-window test to the numerical replay. The original forecasts, uncertainty calculations, clocks and [first transfer edition](https://github.com/ZubinZhou/SpaceWx-Bench/blob/83e9ff499469691160e753e52bcf651da0745b59/reproduce/transfer/RELEASE-20261216.md) remain available. The author list and affiliations require confirmation.

## What information must survive?

Suppose a service can miss at most a given number of reports. One failure can force three predictions to use a common backup. A table of paired errors by lead and calendar month can lose the information needed to tell which predictions would be affected together.

The direction rule uses the forecast when the forecast change continues a recent trend. Its reference uses the latest eligible reading. Each entry below shows how many missed reports can first erase a strictly positive average advantage on complete reports, with file associations and with only year-month grouping. A larger first number means there are failure budgets where the associations change the decision. These budgets are hypothetical.

| Archive | Original | Exclude late reports permanently | Admit them to later histories once eligible |
|---|---:|---:|---:|
| US 1996–2012 | 266 / 234 | 266 / 234 | 266 / 234 |
| Belgium June 2001–2012 | 114 / 101 | 114 / 101 | 100 / 88 |
| Belgium 2013–September 2026 | 292 / 250 | 292 / 250 | 278 / 240 |
| US 2015–29 December 2022 | 92 / 79 | 92 / 79 | 92 / 79 |
| US 2024–September 2026 | 131 / 107 | 133 / 108 | 131 / 107 |

Every whole period shows a difference, as do both sides of the three comparisons on [common target triples](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/results/shared.csv). The earliest US intake already excluded reports outside its window. Its equality cannot test those absent reports. For the original conventions, no one rate produces disagreement in more than two panels. Retaining the exact reported reading alongside year-month reduces the gap to at most three reports.

Of 48 complete decision years counted by panel, 30 show disagreement at some budget under the original conventions. The two uniform policies yield 31 and 29, with 27 years in common. Four cases disappear and two appear. Five years are tied under both and ten lack an initial positive gain. [All years](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/results/years.csv) · [Interpretation and example](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/HISTORY.md) · [Primary comparisons and limitations](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/RESULTS.md)

This follow-up is exploratory. The [record](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/recorded.json) and [plan](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/PLAN.md) disclose an initial independent reading that treated the 2015–22 US history differently. Both later US controls in the [original seal](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/seal.json) admit reports once available for a later decision. Pending reports cannot affect a decision retroactively. The stress test of a hypothetical failure at the current decision holds subsequent history fixed. The old uncertainty bands apply to their original estimands only.

## Why preserve both version and time?

* Replacing the two current US inputs using alternative products at the same deadline changes the measured gain by −0.382 and −0.386 solar flux units under permanent exclusion and later admission. The latter is the original estimate. Four dates explain 80.2% of that net drop. Simultaneous month and quarter bands include zero. [Every lead and the aggregate](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/results/product.csv) · [Alternative product versions](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/RESOLUTION.md)
* Among 4,022 earlier Belgian dates with matching values, the table passes a 13 UTC deadline on 664 dates when the original timing check fails. The early count holds under both table time conventions. For the 4,926 later matches, 37 pass only the table screen using the recorded second and 36 do so at the end of the minute. On 27 February 2003 two exports yield different three-value vectors. Each field occurs in the original bulletin text, but neither vector occurs as a whole. That date was already excluded from the primary comparison. [Clock audit](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/CLOCKS.md) · [Version evidence](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/TABLE.md)
* The institutions use different decision times and share some targets. Historical records do not establish receipt by a user, a future delay rate or superiority of one center.

## Reproduce

Extract the complete package to a short path. Use the outer paper and sources. With CPython 3.11 and its standard SQLite library run `python -IBS check.py out`. For the numerical replay create a clean environment, install the [hash-locked requirements](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/requirements.txt) and run `python -IB check.py rerun --mode replay`. Use new output paths. The [guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/README.md) includes commands for both systems and an example model.

Both modes rebuild 122,346 scheduled uses across both history rules and the product substitution in Python and SQLite. These are repeated uses of the same historical events. The two implementations agree before verification labels are opened. The checks compare 354 erasing counts and test ten invalid or altered cases. The [decision-window audit](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/ASOF.md) in numerical mode removes post-deadline rows and reissues 254,373 estimates across 84,849 overlapping windows of the original study.

The two platforms and a separate build from public components give the same `complete.json` in each mode. Numerical replay verifies 153 transfer outputs and 59 earlier US outputs. The [article checks](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/EVIDENCE.md) include 100 tests and 18 deliberately altered cases. These are independent implementations and runs within the project. Some upstream model training still requires the corresponding original observations.

[Cold starts and environment](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/cold-start.json) · [Paper checksums](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SHA256SUMS) · [History checksums](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/results/SHA256SUMS) · [Offline viewer](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Explore.html)

| Artifact | SHA-256 |
|---|---|
| SpaceWx-Bench-KDD-2027-preview.pdf | `81819f22968b1342a0c3ee381edcc9d1c16a9f73bc7227c012eb077984ad9181` |
| SpaceWx-Bench-KDD-2027-Overleaf.zip | `e8075b5efa4cf957fb133ac7871608d446dedcc6bd57875917ca189c78482e4d` |
| MANIFEST.json | `f4151e8549b2efe0b2bec58f5f5bbf087f353ae8f5a10d27a94c7112704611b6` |
| SpaceWx-Bench-Transfer.zip | `7bf9ef6263d9b26c83a1bbad9423673c5539b22b2e1849d261b309790db2c5d0` |
| Transfer-tables.zip | `0a4ceb6ed23f88101f349389311463c3ac569cdd1ca2afbae322675d63ef2e0a` |
| Explore.html | `a349ab03b9e7436d10924d389277da2883bd163248f1460dbd1dce8af8f4025d` |
| SpaceWx-Bench-KDD.zip | `746a70b1bce20f80b62b84c641da57ec2917f293c7d65a9de127915c9ca45ec4` |
| audit complete.json | `02bc83140d2f664a1620384556639f325698418843d10309b0638b49030f9d80` |
| replay complete.json | `155a865060ef1b55667eb1fb8cac46ccee5bae404c0fa50f8d926af717c906f5` |
| checked-history.json | `5b33e6d7f4a98dce9f3ca117a7f3472f1bdcb5f158b110ccfad65118d3223f07` |
| asof.json | `3831bbf5054a15ae15335b483b0961520197a769bbf00ff088464c07235e91f0` |
| recover.py | `2b068e76a4e694ae43409e83c0fca29ba7dce128a7119a126a5e9f759d2ed97f` |
| recovery.json | `1f34f3924265911e8d113a3549fdbefaf474969fad49fbcba8c6a2c6d5caf7af` |

## Recover without the combined ZIP

Save [recover.py](recover.py) and [recovery.json](recovery.json) side by side without changing their bytes. Check their hashes above. Run the following from that directory.

```sh
python -IBS recover.py components rebuilt.zip --fetch
```

The recovery tool fetches 29 components by fixed public commit and checks every hash without running the downloaded code. Omit `--fetch` to use local files. This includes the [frozen US and six-task component](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/7743bdc45186a72309051e489be3d9dbb82b9132/companions/action/paper/SpaceWx-Bench-KDD.zip) and the [original study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/SpaceWx-Bench-Transfer.zip) with its [result tables](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Transfer-tables.zip). The rebuilt ZIP is 76,235,467 bytes. A second method uses the verified files in `components`, keeping the listed paths and line endings. Run this from the same directory.

```sh
python -IBS components/main/reproduce/transfer/history/kit/rebuild.py other.zip --materials components/full-materials
```

Both methods matched the separately downloaded complete ZIP byte for byte. Rebuilding published evidence cannot recover an unrecorded version or a missing receipt.

## Attribution

Keep the source and project URLs with copies of [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/) data and the [ROB Virtual Observatory Data Center](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core) forecast table. NOAA, IEM and [Camporeale's archive of early US bulletins](https://doi.org/10.5281/zenodo.16620803) are among the sources. Review the [provider conditions](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1a08d25c8b3057104b50142139eee567b5e3120f/reproduce/transfer/history/kit/SOURCES.md) before use. The MIT software license does not grant commercial rights to the Belgian data.
