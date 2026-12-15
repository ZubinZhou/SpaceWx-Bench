# SpaceWx-Bench · Reproducing the paper

**The Value of Forecast Updates at a Fixed Deadline**

[Read the paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/26196786edba3564ddf8366a3183378a9ada89e0/companions/audit/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable Overleaf source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/26196786edba3564ddf8366a3183378a9ada89e0/companions/audit/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Complete download](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/26196786edba3564ddf8366a3183378a9ada89e0/companions/audit/paper/SpaceWx-Bench-KDD.zip) · [Verified version](RELEASE-20261215.md) · [Checks and limitations](kit/EVIDENCE.md)

## What would you have forecast without the update?

At a deadline, a new forecast can improve a regression and still lose to a reading in the same report. And a sensitivity test can require that report to be missing at one lead and available at another. These distinctions are lost when all you keep is an average score per lead.

The smallest example has two reports. Change only which entries came from the same file. Every lead has the same scores and the same minimum disruption in both examples, but only one example permits both rankings to reverse. Open `Start-here.html` in the download to switch the two files on and off and try all 75 historical settings. The reader runs entirely offline. For the arithmetic see [the two-file test](kit/quick.py) and [the short five-CSV proof](../../experiments/audit/why.py).

## Choose the least expensive check that answers your question

| Goal | What to do | Evidence and limit |
| --- | --- | --- |
| Understand the research question | Open `Start-here.html` in the [complete download](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/26196786edba3564ddf8366a3183378a9ada89e0/companions/audit/paper/SpaceWx-Bench-KDD.zip). | Eight synthetic cases, six task examples and 25 overlapping historical panels at three thresholds. The interactive table presents checked results. |
| Challenge the main finding independently | Extract the [small ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/92b30fea804bae668522ddcf06ad92cacf47aa97/companions/audit/SpaceWx-Bench-Audit.zip) and run `python -IBS audit/why.py data/inputs.zip`. | Recomputes the obstruction using five CSVs. No solver, NumPy or stored scores. |
| Check both new and earlier results | Extract the [complete ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/26196786edba3564ddf8366a3183378a9ada89e0/companions/audit/paper/SpaceWx-Bench-KDD.zip) to a short path and run `python -IBS check.py out`. | Reconstructs the paper displays, checks integer proofs, historical consistency and participant cases. Reads sampling bands. |
| Recompute the uncertainty calculations | Install [two hash-locked packages](kit/requirements.txt) and use `python -IB check.py rerun --mode replay`. | Rebuilds the four-task families from resampling units, checks the additional timing and verification tests. Physical refits require the original editions. |
| Test another model | Read the [bulletin walkthrough](../../experiments/audit/PARTICIPANT.md), [streaming radio interface](../radio_stream/README.md) or [D2 submission format](../../experiments/refresh/entry.md). | Keep clocks, alternatives and backups identical. A participant can see public outcomes, so the tests cannot enforce blindness. |

Use CPython 3.11. Detailed [setup, checks and commands](kit/README.md) cover both platforms. Use the files at the outer level. Embedded papers verify [the previous six-task edition](../six/RELEASE-20261215.md) and earlier results. The old version tag remains unchanged.

## What other evaluation tools already answer

| Established question | Complementary question a researcher can test here |
| --- | --- |
| [SuryaBench](https://doi.org/10.1038/s41597-026-06552-5) evaluates models across heliophysics tasks. | Would a forecast user still gain after controlling for first coverage, the backup and shared missing outcomes? Try D1 or D3. |
| The [NASA Swift dashboard](https://ccmc.gsfc.nasa.gov/swift-challenge/index.php) compares F10.7 forecasts and observations. | What does a forecast add to a baseline built from other fields visible at the same deadline? Does the user do better by adopting it directly? See D6. |
| [WeatherBench-X latency wrappers](https://weatherbench-x.readthedocs.io/en/latest/how_to/forecast_latency.html) select the latest eligible prediction for a specified latency. | Can any one bounded set of file delays overturn several comparisons? Which effects survive a uniform delay or a continuous interruption? |
| [Decision Reliability Profiles](https://doi.org/10.3390/a19080676) study targeted case deletion for a pair of fixed predictions. | What if losing one report changes several predictions and their backups on retained dates? What size reversal is achievable under shared file identities? |

These are complementary evaluations. The controls in the paper use the same outcomes and deadlines. They do not measure the relative performance of different software packages. The methods build on established forecasting, perturbation and optimization techniques.

## What the data support

At 3,542 seconds of extra delay per file the hardest individual sign change among ten regressions needs 209 files. A common history needs 230. At a reversal exceeding half of each original gain the hardest separate test needs 490. No history can do it for all ten. The best common size lies between 43.126% and 43.134%. Those bounds describe the recorded data. Removing some periods changes the feasibility answer. The estimated deficit has simultaneous bands spanning zero.

For Kp and flare guidance sharing increases the file count while leaving the largest relative size unchanged. In all 75 settings, simplified perturbations give the same joint minimum or impossibility as full reselection. See the [unabridged study](../../experiments/audit/EVIDENCE.md) for the exceptions and their meaning. No receiver times or future performance are inferred.

[Data sources and permissions](kit/SOURCES.md) · [Evidence by task](kit/EVIDENCE.md) · [Design history](../../experiments/audit/DESIGN.md) · [Full materials](https://github.com/ZubinZhou/SpaceWx-Bench/tree/26196786edba3564ddf8366a3183378a9ada89e0/companions/audit/paper)
