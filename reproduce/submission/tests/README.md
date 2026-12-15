# Test the release as a new reader

Use CPython 3.11 in an empty virtual environment with the hash-pinned wheels from [the main instructions](../README.md). Run from this directory. Replace `PACKAGE` with the path to the [single download](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/joint/submission). Use new, short paths for `review` and `faults`.

```sh
python -IB single_archive.py PACKAGE review 82758238e08bc5256cd7b68f0220441fef096d10fe22f120f82f98e7027b4fb4
python -IBS fault_checks.py PACKAGE review/kit faults
```

The first script verifies the archive digest before extracting and executing it. It performs the audit and numerical replay, then runs the documented participant example independently. On Linux install `refit.txt` and add `--refit` to the first command for the D6 regression fit. `review/accepted.json` lists the checks. `--audit-only` omits numerical runs and cannot support the second command.

The second script alters copies and in-memory records to test the release checks. It expects 34 rejections, including a superseded PDF or source, altered clocks, missing intervals, changed inputs and inconsistent source identifiers. The published result is [faults.json](https://github.com/ZubinZhou/SpaceWx-Bench/blob/full-materials/companions/increment/joint/submission/verification/faults.json). These targeted tests are separate from the 27 original checks of the direction rules.
