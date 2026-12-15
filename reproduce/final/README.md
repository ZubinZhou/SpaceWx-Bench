# SpaceWx-Bench · What Does a Forecast Update Add?

**[Download the current paper and one offline ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/joint/paper)** · [Enter a model](GUIDE.md) · [Report method](https://github.com/ZubinZhou/SpaceWx-Bench/tree/288d7164b642696e81f1aefebb76a153a558f23f/experiments/joint/METHOD.md) · [Design](https://github.com/ZubinZhou/SpaceWx-Bench/tree/288d7164b642696e81f1aefebb76a153a558f23f/experiments/joint/design.md) · [Follow-ups](https://github.com/ZubinZhou/SpaceWx-Bench/tree/288d7164b642696e81f1aefebb76a153a558f23f/experiments/joint/sensitivity.md) · [Model adapter design](bridge.md)

Use `SpaceWx-Bench-Article.zip`. Extract once to a short new directory, for example `C:/swx` on Windows. Run the commands in that directory, leaving the inner archives closed. The scripts in the public source tree document the implementation. The one-download route also supplies the numerical inputs. Verify the outer SHA-256 against the published digest before running code.

## Pick the check you need

Use CPython 3.11 on x86-64 Linux or Windows. Each command needs a destination that does not yet exist. A CPU suffices. The runs use local files. The optional installation step can use a local wheel cache.

| Goal | Command | What it checks |
| --- | --- | --- |
| Inspect the article without installation | `python -IBS check.py out` | Manuscript and table identities, 32 primary timing problems, four adapter proofs, numerical claims, recorded follow-up results and rejection tests. |
| Recalculate the results | `python -IB check.py run --mode replay` | Additional historical score and interval calculations, all 30 joint files, 36 original and follow-up timing problems, and three participant runs on frozen input views. |
| Also train the D6 regression families | `python -IB check.py fit --mode refit` | The full path plus both radio designs, including the independent chronological fit. Use the Linux environment for this path. |

Only the audit works with the Python standard library alone. For scoring install the pinned NumPy wheels in a new environment. For the optional fitting path substitute `refit.txt`, which also includes the scoring requirements.

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python -IB check.py run --mode replay
```

Read `run/complete.json` for the final status. The destination also contains the following evidence.

* `portable.json` binds 147 exact files. It covers 33 earlier CSVs, 14 generated TeX tables, 30 joint outputs, 10 model-entry records and 60 files of submitted predictions or scores across three workers. Some values appear in more than one check. The replay and optional refit must match `portable-lock.json` byte for byte. The separate completion receipts include operating-system metadata, so their hashes can differ.
* `claims.json` traces selected quantitative statements to the calculations. `mutations.json` records deliberately changed phrases that the checks rejected. These tests supplement expert review.
* `examples.json` verifies four report costs with an independent calculation. It counts repeated index transmissions, audits both coupled NCEI days and gives the small-integer certificate in the paper. `theory.json` checks finite examples of the two mathematical constructions.
* `study/joint.csv` gives exact results by task, archive, period, cap and question. `study/thresholds.csv` and `study/shared_witness.json` cover the exploratory stress tests. `study/expanded.csv` retains all 81 policy comparisons under each resampling choice. `study/verifiers.csv` identifies missing and conflicting records.
* `paired/trace` retains the earlier source and row checks. `cases` contains independent model-entry and timing results. See the [walkthrough](GUIDE.md) to submit a fixed model.

## Which manuscript and which data?

The top-level PDF and Overleaf ZIP are the active revision. Two dependencies are embedded unchanged. `SpaceWx-Bench-Evidence.zip` contains the older paper and replay of the paired studies. Its PDF is an archived input to its original checks. `SpaceWx-Bench-Joint.zip` contains the shared-report experiment, loss tables, software tests and delivery certificates. `scores` contains only hash-checked outputs needed for the small audit. The full replay computes them again from the sealed numerical inputs. Author details await approval. This is a research draft.

The numerical bundle reproduces comparisons on archived records and D2 sufficient statistics. No hidden test period, future versions or measured reception logs are assumed. Inputs and outcomes carry different dates. Perturbations to evaluation-time delivery hold training fixed. These checks do not establish actual system behavior or prevent deliberate use of public labels.

The raw D2 tree refit has [separate provider and exact-edition requirements](https://github.com/ZubinZhou/SpaceWx-Bench/blob/ed2595ef466cc03c2fab6e33ce18bce2069d6163/reproduce/COVERAGE.md). The archive cannot substitute for unavailable original data. Earlier calendars, disclosures and [supporting studies](https://github.com/ZubinZhou/SpaceWx-Bench/tree/7221bfb4c94e88ca0af0ef80dd8c58fb0d4320e0/companions) keep their own provenance and locks. Code uses the MIT license. Original data and numerical derivatives retain source-specific terms. See `SOURCES.md`, `docs/UPDATE-SOURCES.md` and the study documentation.

## Rebuild the new typeset elements

Run `python -IBS tables.py run/study regenerated` after the numerical replay. The four generated TeX input files are checked against the article during every audit. The command `python -B draw.py run/joint/example.json run/study/joint.csv joint.pdf` also regenerates the shared-report figure with Matplotlib 3.9.4 and ReportLab 5.0.1 in a plotting environment. The released PDF contains all six vector figures. Overleaf instructions are inside the top-level source ZIP. Its previous 19 table fragments and five figures are byte-identical to the corresponding members of the previous revision.
