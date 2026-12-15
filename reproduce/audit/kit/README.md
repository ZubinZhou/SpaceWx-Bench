# SpaceWx-Bench

## What a forecast update adds at a fixed deadline

A daily bulletin can supply both the observation a model would use as a backup and forecasts at several leads. A sensitivity check that changes arrival separately for each lead can inadvertently keep and remove the **same report**. In a historical comparison of ten regression gains, that changes an answer from feasible to impossible.

Use the [publication guide](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/audit/README.md) to check the SHA-256 of `SpaceWx-Bench-KDD.zip` first. Extract it in a short writable directory. The PDF, source and reader at its root correspond to this edition. Keep the two inner ZIPs intact. They preserve earlier releases including historical versions of the paper.

### First look

Open [Start-here.html](Start-here.html) locally with JavaScript enabled. It has no external dependencies. Mark either file late in the two-file example, switch between a sign change and a reversal exceeding half the original gap, then inspect any of 25 panels. The examples distinguish a ranking in this archive from a claim about future delivery. A text explanation and a numerical index are in [EVIDENCE.md](EVIDENCE.md).

For the arithmetic, use CPython 3.11 without external packages. The first command reads the inputs without executing any code from the nested archives. The second command verifies and runs the bundled Python modules. Always choose new output directories.

```sh
python -IBS quick.py
python -IBS check.py out
```

- `quick.py` enumerates the synthetic example, computes one illustration per task and checks a three-lead inequality from five CSVs. It does not need the larger proof search. Use `--json` for the underlying numbers.
- `out/complete.json` records input and output identities. `out/claims.json` connects current claims to calculated values. `out/legacy/article.json` records the earlier checks. `out/rejections.json` lists changes that the article checks rejected.
- `out/tables/` contains the comparison figure and complete table rebuilt as LaTeX. `out/legacy/tables/` contains the earlier exhibits. `out/Start-here.html` must match the bundled reader byte for byte.
- `out/timing/` contains costs, bounds and participant results. `out/study/` contains the extracted code and data for the [smaller study](https://github.com/ZubinZhou/SpaceWx-Bench/blob/60614884e08838d7b5464dcede03fc1e8ec22a2f/experiments/audit/README.md). Use its `audit/PARTICIPANT.md` and `audit/REPLAY.md` for the full interface and schemas.

### Recompute the statistical results

Use a fresh x86-64 CPython 3.11 environment on Windows or Linux. The reference interpreter is 3.11.14. The following commands use a POSIX shell. On Windows use `.venv\Scripts\python.exe` instead of `.venv/bin/python`. The install requires a package index or a matching wheel directory. The replay itself is offline. It needs no optimizer, GPU or institutional login. Keep the output path short, especially on Windows, and allow at least 2 GB for intermediate files.

```sh
python -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
.venv/bin/python -IB check.py rerun --mode replay
```

For a wheel directory, add `--no-index --find-links DIR` to the install command. Compare `rerun/complete.json` with the [reference records](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/audit/RELEASE-20261215.md). Machine metadata is separate. Numerical mode includes the matching tests and rebuilds the three nested four-task interval families from resampling-unit losses and counts. It checks an independent time-state calculation, the recorded-verification alternatives and every documented block omission. The audit mode uses stored sampling results. Neither mode retrains all upstream models.

### Bring your own bulletin rule

After the standard-library check, work from the same directory. The example has no numerical dependencies. Change the second line to a program you control. Return a prediction for every supplied file and target, without using outcomes, later versions or other evaluation rows.

```sh
python -IBS out/study/audit/participant.py prepare out/study/data/inputs.zip views.csv
python -IBS out/study/audit/example.py views.csv mine.csv
python -IBS out/study/audit/participant.py score out/study/data/inputs.zip mine.csv answer
```

The feature export has 7,409 eligible file and target combinations. The scorer keeps 2,738 scheduled decisions across two overlapping archives, including fallback cases. `answer/scores.csv` compares admitting versus withholding the last cycle for the same rule. The joint budgets of the rounding example are 4, 4, 8 and 8 in archive pairs for 2023–25 and January–September 2026. They measure delivery sensitivity. A higher count does not establish a better prediction. The score command reads CSV data. Never run an untrusted participant program.

For other inputs see the [D2 model interface](https://github.com/ZubinZhou/SpaceWx-Bench/blob/60614884e08838d7b5464dcede03fc1e8ec22a2f/experiments/refresh/entry.md), [streaming D6 example](https://github.com/ZubinZhou/SpaceWx-Bench/blob/5b34235b11630dcb6beaab9a8c287be0f2edd483/reproduce/final/GUIDE.md) and [fraction calculator](https://github.com/ZubinZhou/SpaceWx-Bench/blob/4c31bd038af6b959370e99e529b72c06a7541a38/experiments/fractions/CERTIFICATE.md).

### Check a manuscript or rebuild the download

- Source compilation instructions are in the editable ZIP. Use the outer preview and the matching source. `check_review_pdf.py` is an optional preflight with PyMuPDF in a separate environment. It is outside the numerical dependencies. Exit code 2 flags a pending byline, 1 flags mechanical issues and 0 still requires manual review.
- Run `python -IBS rebuild.py rebuilt.zip` on the extracted files. In the code checkout, use `python -IBS reproduce/audit/kit/rebuild.py rebuilt.zip --materials PATH_TO_MATERIALS`. Use the matching commits from the guide. Compare the hash before use.
- The release hashes detect changed bytes. For scientific scope and provenance, read [the limits](EVIDENCE.md) and [source terms](SOURCES.md). Retain those files in any redistribution. Report a different edition separately.

The paper is a submission draft. The authorship block awaits confirmation. This is a historical research benchmark. It supplies no probability of a delay, prospective test or operational warning service.
