# SpaceWx-Bench · What Does a Forecast Update Add?

This is the action edition of the six-task research benchmark. Use the outermost PDF and Overleaf ZIP. [Download and version guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/action/README.md) · [Map from claims to files](EVIDENCE.md) · [Sources and terms](SOURCES.md)

## Can the same scores support opposite decisions?

Open `Start-here.html` locally after extracting the ZIP. The page runs offline. Move the number of late reports to 200 for history plus forecast on the recent dates. With three forecasts per file, the lowest mean improvement is **+0.078** solar flux units. Remove the link between leads but keep each lead's monthly pairs of errors. The same summaries permit **−0.020**. The page also shows all seven comparisons, annual choices, alternate clocks and a counterexample with two files. A budget is a stress scenario. No delivery rate is assumed.

### Run the two-file test on its own

Use CPython 3.11 from this directory. All output paths must be new.

```sh
python -IBS matching.py two-reports.csv -k 1 --witness proof.csv --profile profile.json
python -IBS verify_matching.py two-reports.csv proof.csv -k 1 --profile profile.json
```

Both columns contain a gain of 3 and a loss of 1. Removing either original row leaves 2 over four scheduled uses. The other matching can lose a row worth 6, leaving −2. The checker verifies the source of every cell and the optimality of both results. It also checks a smaller export sufficient for the original curve at fixed weights.

For your own rectangular data, provide `file,group,lead1,lead2,...`. Use unique file keys. The group can be the decision month or any other declared restriction. Each entry is **baseline loss minus updated loss** as a decimal with at most ten places. One late report must set every entry of its row to zero. There are no blanks and every file can be late. Set `-k` between 0 and the number of rows. A tick represents 10⁻¹⁰ loss units. Use the [general calculator](https://github.com/ZubinZhou/SpaceWx-Bench/blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/bundle.py) for a schedule with ineligible files or missing lead slots. If the two methods use different backups or must reselect earlier files, use a new replay of those alternatives.

### Recompute on historical inputs

From the root of the extracted complete archive, with a short writable path and at least 2 GB of free space, run

```sh
python -IBS quick.py
python -IBS check.py out
```

The first command needs only the action archive and `quick.py`. The second needs all files in the manifest. It checks the archives, redoes the recent forecasts' paired scoring and D2 validation choices, runs a participant, verifies the earlier evidence, reconstructs the guide and checks the article. It reads stored model estimates and sampling results. Examine `out/complete.json`, `out/audit.json`, `out/examples.json` and both sets of witnesses in `out/matching/`. Inspect the earlier edition under `out/previous/` only to trace an earlier result.

### Refit the radio regressions and replay the numerical analyses

Use a fresh x86-64 CPython 3.11 environment on Linux or Windows. The reference interpreter is 3.11.14. On Windows replace `.venv/bin/python` with `.venv\Scripts\python.exe`. No GPU, optimizer or provider login is required.

```sh
python -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
.venv/bin/python -IB check.py rerun --mode replay
```

For offline installation add `--no-index --find-links DIR` pointing to a local wheel directory. The check itself uses no network. Compare the SHA-256 of `rerun/complete.json` with the [reference records](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/action/RELEASE-20261215.md). System information is separate. The numerical mode runs all earlier public checks, refits the action study, recomputes its historical choices, uncertainty and stresses, and compares all 59 result files. D2 selection uses loss arrays from the released models. Some other replay steps use released predictions, block or orbit summaries. Neither mode refits every upstream model. On Windows use a directory where your account can create and remove private temporary folders. A restricted sandbox can block cleanup in an earlier test even if ordinary file writes succeed. See [coverage](EVIDENCE.md).

### Enter a forecast

After either check the study is unpacked. The example below uses `out` from the offline audit. Run the first and last lines unchanged. Replace the middle command with a program appending one `estimate` per row. No import of user code is required.

```sh
python -IBS out/study/action/participant.py export out/study/data menu.csv
python -IBS out/study/action/my_rule.py menu.csv my.csv
python -IBS out/study/action/participant.py score out/study/data my.csv scores -k 10
```

Only use information available at the row's deadline. Public test data cannot enforce blindness. The [interface guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/PARTICIPANT.md) covers units, clocks and backup behavior. The example compares a clipped partial update to the reading. All three failure rules lose the positive gain at 147 files, even though their worst errors can differ.

#### Optional check in another language

The [AWK example](forecast.awk) consumes only the unquoted integer menu produced by this edition. It processes one row at a time and needs no numerical packages. With AWK available, run

```sh
LC_ALL=C awk -f forecast.awk menu.csv > independent.csv
python -IBS out/study/action/participant.py score out/study/data independent.csv independent -k 10
python -IBS check_entry.py out/study independent_tests
```

The first line uses POSIX shell syntax. On Windows run the third line with `--awk "PATH_TO_AWK.EXE"` to avoid shell redirection. This optional check runs three frozen rules, compares the exported menu, submissions and scores, and tests truncated inputs. It adds no new model result. It is independent code in the same project.

### Rebuild the distribution

Run `python -IBS rebuild.py rebuilt.zip` from the extracted archive or `python -IBS reproduce/action/kit/rebuild.py rebuilt.zip --materials PATH_TO_MATERIALS` from the matching code checkout. The guide identifies the commits. In either case the script checks every manifest entry and writes a deterministic ZIP. Verify the archive hash against the public version record before running any code.

The author block in the preview awaits confirmation. There is no submission or acceptance claim. The historical experiments give no receiver log, estimate of outage frequency or prospective performance.
