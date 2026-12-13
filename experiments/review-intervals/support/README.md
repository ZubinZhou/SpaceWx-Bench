# Solar Orbiter parent-product check

[Design](design.md) · [Archive files and stop report](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/review-intervals/support) · [Why these hours?](../README.md)

We fixed 40 targets for which a single recovered reading could potentially settle both rankings, plus 40 same-phase controls. The NASA SPDF listing lacked four of the 53 days, all for candidates, covering seven of the 40 hours. We downloaded the other 49 versioned daily files (267,463,032 bytes).

**The quality and physical-range audit stopped.** A control at 12 UTC on 3 October 2025 contains 2,766 records but only 2,737 unique times. At all 29 repeated times the two radial velocities and densities disagree. We do not select a record, average the pair or report a partial support estimate. This finding concerns one particular v02 archive file. It says nothing about the cause or the quality of this mission generally. We changed no verification or ranking.

## Reproduce the stopping condition

Use the [CPU environment](../../../reproduce/VERIFY.md) with `cdflib==1.3.6`. Obtain the small study directory from the [full-materials branch](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/time-transfer/review-intervals/support). The following command assumes that checkout is beside the code, named `materials`.

```sh
python -B experiments/review-intervals/support/replay.py --study ../materials/companions/time-transfer/review-intervals/support --cache .replay/pas --out .replay/halt.json --run .replay/audit
```

Omit `--run` to check the published roster and CDFs alone. Use `--offline` with a populated cache. The wrapper runs the original `audit.py`, verifies the specific conflict and rechecks just that control. Only the exact expected stop generates a report. Any other failure aborts. The [subsequent clock inventory](timestamps.md) asks only about presence of time stamps.
