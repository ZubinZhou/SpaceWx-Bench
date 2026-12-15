# Reproduce the six-task paper

[Paper](https://github.com/ZubinZhou/SpaceWx-Bench/blob/8a022d421c0153f71715e3594ba32b561c691f85/companions/fractions/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/8a022d421c0153f71715e3594ba32b561c691f85/companions/fractions/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Single download](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/8a022d421c0153f71715e3594ba32b561c691f85/companions/fractions/paper/SpaceWx-Bench-Six.zip) · [Audit and numerical replay](kit/README.md) · [Evidence by task](kit/EVIDENCE.md)

This guide identifies the 15 December 2026 six-task draft of **SpaceWx-Bench: The Value of Forecast Updates at a Fixed Deadline**. In the outer download use the PDF next to `check.py`. The two inner archives keep earlier studies and drafts intact. The historical version tag and the underlying protocols are unchanged.

[Fixed commits and receipt hashes](RELEASE-20261215.md) · [Read six calculations](RELEASE-20261215.md#inspect-selected-calculations-without-running-the-archive) · [Cross-platform checks](cold-start.json)

## Start with one download

Download [SpaceWx-Bench-Six.zip](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/8a022d421c0153f71715e3594ba32b561c691f85/companions/fractions/paper/SpaceWx-Bench-Six.zip) (42,847,494 bytes). Check its SHA-256 before extracting to a short path. Keep the two inner ZIP files closed.

~~~
e21fe303ba9137c90dc187a2eb490052756dad178fec0e779e08cd3ad7d736a3  SpaceWx-Bench-Six.zip
~~~

Use CPython 3.11 in the extracted directory with a fresh output name. No GPU, package installation, network connection or original observation archive is needed for this audit.

~~~sh
python -IBS check.py out
~~~

The run ends with `out/complete.json`. Check the edition `six-20261215` and status `verified`. Here are three ways to inspect a claim.

1. **Could the forecast have used a later file?** Open `out/trace.json`. On 31 May 2025 two issues from the same nominal cycle predict 3.33 and 7.67 for the first Kp bin of 2 June. Only the lower value meets the 12:35 UTC archive rule. A receipt time is still unknown.
2. **Can an intermediate forecast beat both endpoints?** Follow the [pair example](kit/README.md#try-a-new-pair-of-forecasts). It uses separate forecast and verification files. Check the strict interval on the example, then supply your own pair. In the study, two flare services share such an interval in only one of four periods.
3. **How do the numbers reach the paper?** Match `out/display-rows.json` and the nine files in `out/tables` to the editable source. See `out/article.json` for the cross-edition schedules and selected claim checks. The audit can detect changes to the tested statements. It cannot certify the interpretation of every sentence.

## Run the numerical checks

Start in an empty CPython 3.11 environment on Windows or Linux x86-64. Run these commands from the extracted download.

~~~sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python -IB check.py rerun --mode replay
~~~

The installation requires a package index or local wheels. The calculation then runs offline. [Coverage and limits](kit/README.md#recompute-the-public-results) distinguish fresh calculations, grouped reconstructions, stored simulation summaries and original-data training. For the four extensions, 102 bulletin positions can be replayed and 72 physical estimates reconstructed from grouped records. Keep the 20 positions without estimable uncertainty in the report. A certificate conditional on the allowable outcomes does not bound sampling uncertainty. Access to the original observation versions is required for [full reconstruction of the four studies](../../experiments/fractions/REPLAY.md).

## Recover the outer ZIP

Use [the code directory](kit/) from this edition. Place the unchanged [previous study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/2e7c32eb8b0b63f64609a5d8f0fa5bfe4d550567/companions/increment/joint/submission/SpaceWx-Bench-Submission.zip), [four-task study](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/921fc68f6a14cd3ef5465f0f069eca12176c2866/companions/fractions/SpaceWx-Bench-Fractions.zip), [PDF](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/8a022d421c0153f71715e3594ba32b561c691f85/companions/fractions/paper/SpaceWx-Bench-KDD-2027-preview.pdf) and [editable source](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/8a022d421c0153f71715e3594ba32b561c691f85/companions/fractions/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) in a new directory named `assets` with their original names. From `reproduce/six`, run the command below. Use a new output path. This verifies each asset against the [manifest](kit/MANIFEST.json) and checks the final archive against [its digest](kit/ARCHIVE.sha256).

~~~sh
python -IBS kit/rebuild.py assets recovered.zip
~~~

## Reader and author checks

[Run a new solar model](../submission/README.md#try-the-participant-interface) through the previous study or [evaluate your own paired forecasts](../../experiments/fractions/CERTIFICATE.md). Inspect the [data terms](kit/SOURCES.md) and [source credits](kit/docs/UPDATE-SOURCES.md). The reports and historical simulations support research. Use official services for warnings.

The byline is pending author confirmation. After updating `authors.tex` and recompiling, users with PyMuPDF can run `python -IB check_review_pdf.py main.pdf` from this directory. Status 2 on the published preview indicates a pending byline. Status 1 means a layout or content check failed. Status 0 still requires human review. The manuscript includes a disclosure of AI assistance.
