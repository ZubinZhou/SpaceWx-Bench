# Can the forecasts be reproduced using only the decision window?

This test runs in numerical replay. It started as an optional timing check on the [transfer edition](https://github.com/ZubinZhou/SpaceWx-Bench/blob/6d5d8b78aeb1e6e74f5d9e40bc41088a04935ec8/reproduce/transfer/RELEASE-20261216.md). It was run after publication. It does not change the data, forecasts, scoring rules or paper. Keep the [original data conditions and credits](https://github.com/ZubinZhou/SpaceWx-Bench/blob/61c3e7a784af399d6dea45f68a8ff3e337cea11d/reproduce/transfer/kit/SOURCES.md).

## An additional failure mode

Excluding a late value at the end of a program may be too late. The value could already have displaced an admissible report, changed the backup or affected the choice of edition. Here we withhold the rows before the selection logic runs.

1. Work from the event file, independently determine each decision date and clock, and omit later records. Give the selection and forecast functions only the current date and up to seven earlier dates from the relevant source. Alternative US channels are limited to their current date. Reverse input order. Strip the Belgian table fields except for its explicit retrospective agreement diagnostic. Block the reader from opening the verification member.
2. Run the released selection and forecast functions in each window. Compare every resulting field, including input identifiers, priors and fallbacks, against the sealed forecasts. Check the multiset of split-product edition candidates with multiplicity.
3. As a negative control, on the first active decision in each scenario, withhold all current messages as well. Require a different record with the declared common fallback.

## Results

All 254,373 scheduled estimates across 84,849 decision windows and 2,672 additional edition candidates were reproduced. The 29 withholding tests changed the corresponding active decisions to fallbacks. The filter omitted 10,194 post-deadline occurrences across the overlapping windows and screens. This count includes repeated applications. It does not estimate late reports or service reliability.

Windows and Linux x86-64 with CPython 3.11.14 produced the same [record](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/transfer/asof/asof.json) with SHA-256 `3831bbf5054a15ae15335b483b0961520197a769bbf00ff088464c07235e91f0`.

## Reproduce

The current replay writes `rerun/asof.json`. To run the check again independently, keep `asof.py` in place and use the command below. For the earlier edition, first run the complete numerical replay. Save [asof.py](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/main/reproduce/transfer/asof.py) next to the extracted complete package's `check.py`. Verify its SHA-256 `005435fa7e2a33c73d09f2676ef097093d284fd8141a7afb6c761d2c908113ab`. From that directory run

```sh
python -IBS asof.py rerun asof.json
```

This uses the `transfer/` and `report/` directories below `rerun`. No network, labels, numerical dependency or new training is required for this extra check.

**Scope.** This tests the software given the selected times and archived inputs. Preprocessing and the clock definitions still matter. The study has a separate independent parser and forecast calculator. The disagreement between the [recorded table and printed time](https://github.com/ZubinZhou/SpaceWx-Bench/blob/61c3e7a784af399d6dea45f68a8ff3e337cea11d/reproduce/transfer/kit/CLOCKS.md) is one reason to keep those questions separate. No subscriber logs are available here.
