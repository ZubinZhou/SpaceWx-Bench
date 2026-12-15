# SpaceWx-Bench · What Does a Forecast Update Add?

[Review PDF](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Overleaf source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Complete ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip) · [Checksums](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SHA256SUMS) · [Reproduction guide](kit/README.md) · [Data terms](kit/SOURCES.md) · [Fixed version and recovery](RELEASE-HISTORY-20261216.md)

**What must an archive keep to tell whether updating helps?** Suppose one report supplies forecasts at three lead times. If it misses a deadline, the service may have to switch all three uses to a backup. A score table can preserve every pair of errors within each month and lead time yet lose the links that determine which forecasts must switch together.

## A decision you can check in a minute

Save the [offline explorer](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Explore.html) and open it in a browser. Choose Belgium from 2013 onward and the direction rule versus the current reading. Suppose at most **250 of 4,574** complete reports fail. With their links intact, the worst permitted case still reduces mean absolute error by 0.0492 solar flux units (sfu). With only the month and year, the same errors can permit a loss of 0.0012 sfu. Try 5% instead. Both give the same decision there.

* **Across archives** the two answers differ for some budgets in each of five historical panels. No one rate works in more than two panels. Adding the reported reading to the month narrows the difference in thresholds to 0–3 reports. [All comparisons](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/RESULTS.md) · [Methods](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/METHODS.md) · [Tables](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4/companions/transfer/Transfer-tables.zip)
* **Across years** the original conventions give different answers in 30 of 48 full decision years counted by panel. Does a late report enter the history of a later decision? With permanent exclusion the count is 31, with later admission it is 29. Only 27 are common. The original US controls both allow later admission. This additional comparison is retrospective. [History rules and exceptions](kit/HISTORY.md) · [All years](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/results/years.csv)
* **Across products** a US substitution changes the measured gain from 0.963 to 0.578 sfu. Four dates account for 80% of the drop. Simultaneous monthly and quarterly intervals include zero. On 664 of 4,022 earlier Belgian dates with matching forecast numbers, only the table clock passes the cutoff. [Clock checks](kit/CLOCKS.md) · [Version example](https://github.com/ZubinZhou/SpaceWx-Bench/blob/11a6eea98f69436742c511d6562056a049e52842/experiments/transfer/TABLE.md) · [US field check](../README.md#inspect-the-reported-fields)

The institutions forecast overlapping targets with different lead times. The comparison tests how benchmark records affect a historical decision. It cannot rank the centers, establish when a subscriber received a message or predict how often failures occur.

## Reproduce or adapt the analysis

Verify the [complete ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip) against SHA-256 `746a70b1bce20f80b62b84c641da57ec2917f293c7d65a9de127915c9ca45ec4`. Extract to a short writable path. Use the outermost PDF and sources. Author details await confirmation. From the extracted directory run the following with CPython 3.11 and its standard SQLite library.

```sh
python -IBS check.py out
```

Compare `out/complete.json` with the [two-platform results](cold-start.json). The audit rebuilds the history comparison in Python and SQL, tries a separate model, verifies the article and checks stored outputs. For the numerical replay, install the hash-pinned requirements in a fresh environment and run `python -IB check.py rerun --mode replay`. The [commands](kit/README.md) include participant examples. The [evidence map](kit/EVIDENCE.md) distinguishes public replays from upstream training that still requires historical observations.

[First transfer edition](../RELEASE-20261216.md) · [Original study checks](../study-verification.json) · [Independent decision-window test](kit/ASOF.md) · [History results](https://github.com/ZubinZhou/SpaceWx-Bench/blob/3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/README.md)

For scientific use. Preserve the [source notices](kit/SOURCES.md). Belgian data are from [SIDC, RWC Belgium, Royal Observatory of Belgium](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/) and the [ROB Virtual Observatory](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core). Code is under the MIT license. Data retain provider terms.
