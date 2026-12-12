# AlphaSolar-Bench R2 Paper Replay v1.0.0

This artifact regenerates the paper's coverage figure, matched-origin scores and reference baselines for the public historical replay. The public reference rosters contain 491 C1 origins for Wind total magnetic field at +72 h and 8,055 C2 origins for Kyoto Dst at +24 h. C2 verification hours end by December 2025 and have provisional label status.

## Reproduce the paper

Unpack the archive and use isolated Python 3.9 and 3.11 environments. Install `requirements-c1.txt` and `requirements-figure.txt` in the Python 3.9 environment and `requirements-c2.txt` in Python 3.11. The documented exact-reference reconstruction has been tested on x64 Windows.

From the unpacked directory, replace `PYTHON39` and `PATH_TO_PYTHON311` with the corresponding Python executables and run:

    PYTHON39 -B reproduce_paper.py --python-c2 PATH_TO_PYTHON311 --work replay

The command checks the package manifest, downloads the registered 235 source files, rebuilds the two exact public reference forecasts and verifying values, scores the included study forecasts, and regenerates the paper outputs. If the exact files were already acquired from official sources, add `--source PATH_TO_EXACT_PUBLIC_DOWNLOADS` to reuse them. The rebuild verifies their hashes again. An optional `--python-figure` permits a separate environment with the pinned plotting dependencies. The output directory must be new.

- `replay/paper/coverage_bias.pdf` is the paper's vector figure. A 300 dpi PNG is generated alongside it.
- `replay/paper/coverage_bias.csv` and `.json` report the coverage, paired scores and bootstrap intervals. The command checks the headline results against the registered evidence.
- `replay/verification.json` records the verified output hashes.
- `SUBMISSION_FORMAT.md` documents the generic evaluator for new-model predictions, including the CSV schema.

## Scope and attribution

The supplied per-origin CSVs are study-generated, frozen forecast outputs. They cover the paper's Surya, image and scalar comparison arms, with no observations, model checkpoint weights, FITS images or local reference packets bundled. The two scalar reference models are rebuilt from exact public source files, and the other arms' scores are regenerated from their supplied forecasts. The experiment is historical archive replay.

`DATA_SOURCES.md` lists provenance, acquisition routes, source terms and attribution. Cite `CITATION.md` for this artifact version and retain its package checksums.
