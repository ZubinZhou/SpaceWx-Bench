# Verify the research draft

[Article and source](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/paper) · [Offline overview](radio_entry/README.md) · [Chronological entry](radio_stream/README.md) · [Original D2 observations](COVERAGE.md)

## One download

Download the [Evidence ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/paper/SpaceWx-Bench-Evidence.zip) and check SHA-256 `18b3c7515f4e5cbcb42d3d60c0be7ca1effa12babcf5873765e763588afb6bc1`. Extract the outer archive into a short writable directory. With CPython 3.11, run `python -IBS check.py audit` there. The standard library is enough to build 19 table files and trace selected claims. See `audit/complete.json` and [the offline guide](EVIDENCE.md) for score replay and model entry.

To build this archive from both matching checkouts, start in the source root with unchanged line endings and run `python -IBS reproduce/assemble_article.py ../full-materials/companions evidence.zip`. It validates file hashes before writing. ZIP compression can vary with the zlib build. Compare the uncompressed members and manifest when necessary.

[Check the focal scores from a closed archive](READ-SCORES.md) with one standalone script. It recomputes the geomagnetic comparisons from annual strata, rebuilds the radio inputs and checks the published coefficients on the eligible training rows.

## Choose a check

| Goal | What to run | What is held fixed |
| --- | --- | --- |
| Review the conditional studies | [One offline ZIP](radio_entry/README.md) | Archived inputs, predictions and summary data. The optional D6 fit uses dated labels. |
| Test an entry or check for accidental use of later rows | [One case per message](radio_stream/README.md) | The published folds, input fields, reception assumptions and scoring calendar |
| Check the printed evidence | The commands below | Source ZIP, published CSVs, training receipts and clock records |
| Refit the central D2 comparison | [Raw-file checks](COVERAGE.md) | Exact OMNI2 editions, masks and model settings in two tree arms |
| Inspect the earlier models, policy comparisons and archive versions | [Earlier experiments](VALUE.md) | Each original protocol and scoring population |

## Verify the tables, numerical statements and provenance

Use the main and full-materials checkouts from the same publication. Preserve their bytes. Git clients with newline conversion can use `git -c core.autocrlf=false clone`. Here `../full-materials/companions` is the companion folder of the sibling checkout. Start in the source root with CPython 3.11 and new output names. These checks use only the standard library and have no network calls.

```sh
python -IBS reproduce/verify_conditional.py ../full-materials/companions proof
python -IBS reproduce/test_conditional.py ../full-materials/companions rejection-tests.json
```

The first check regenerates the 19 external table inputs of the current article. It verifies the ZIP digest, input links, citations, D2 refit receipts, D6 source example, two platform results and the reference entry hashes. It reads the stored outcomes to audit scores. It does not train or issue a prediction. `proof/passed.json` records the check and `proof/rows.json` identifies the referenced rows by file, line and selection keys. The row trace includes 836 distinct rows and 152 explicitly tested field values, plus checks on sums, identities, signs and uncertainty. The earlier [value study audit](VALUE.md) includes the five retained value tables and selected older claims.

For the deterministic preview, SOURCE_DATE_EPOCH was set to the numerical archive cutoff of 13 December 2026 at 15:09:54 UTC. The embedded PDF timestamp is a reproducible build setting. Use the release receipts and Git history for the sequence of checks.

The second command changes one input at a time in memory and checks that the scientific tests reject 17 alterations. The checks include the signed early contribution, missing-case denominators, an uncertain Kp result, a nonexistent 69 h earlier issue, an extra training label count, shared file delivery, a fake change on a repeated number and an overstated joint interval. These tests are specific to the research draft. They do not verify every sentence, interpretation or relevant publication.

## Build the article

Download [the article ZIP](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip). Its SHA-256 is `7f9f727e7d385a7e87e02c30508b95f37df48faadcfbdf23ab6bec8aa6b4a320`. Extract it into a separate directory. On TeX Live 2026 with the installed `acmart` class, run `pdflatex -no-shell-escape -halt-on-error main.tex` three times. Alternatively, select the root `main.tex` and pdfLaTeX after importing the ZIP into Overleaf. All figure PDFs and table sources are included. No bibliography fetch, training run or provider access is needed. The author metadata remains pending. Compiled pages can differ with changes in fonts, class version or author list.

## Reading the results

Compare the information available to each arm before interpreting a signed difference. In D2 a positive Dst-minus-wind loss favors wind. The early contribution is a signed sum divided by the total signed sum. In D6 a negative augmented-minus-base error favors adding a field. This comparison and changing just the forecast value in a fixed model can have different sizes. Neither tests how quickly the bulletin reached a user. The delivery bounds apply under their specified caps. The recent analyses are exploratory on previously visible periods. The older results, including numerical discrepancies, remain accessible.
