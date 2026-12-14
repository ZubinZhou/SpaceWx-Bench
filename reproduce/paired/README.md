# What does the second update add?

[Download the one-file paper replay](https://github.com/ZubinZhou/SpaceWx-Bench/raw/refs/heads/full-materials/companions/increment/paired/SpaceWx-Bench-Paired.zip) · [Design and interpretation](pairs.md) · [Reference tables and receipts](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/paired)

One archive covers the two conditional studies, report delays and the comparison of four information sets. Use it for offline review without credentials, raw provider files or a GPU. It includes the previous two kit versions intact. **Extract the outer file only.** Use a short writable directory on Windows and a new output path for each command. Verify the download against the SHA-256 on the results page.

## Start here

Use CPython 3.11 on 64-bit Windows or Linux x86-64. In an empty environment in the unpacked folder run

```sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r requirements.txt
python -B run.py run
```

Only installation needs access to wheels. The replay runs offline. For a quick check of the joint alternatives alone use `python -B run.py quick --pairs-only`. To refit the two families of D6 regressions from dated records, install the hashed `refit.txt` in the same way, then run `python -B run.py trained --refit`. The D2 comparisons use archived losses. A [different exercise](https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/COVERAGE.md) reconstructs the two D2 tree arms from observations. The offline review does not depend on that exercise.

On success, look for `run/complete.json`. A log without that receipt is insufficient. The full run reproduces 25 score files, four delay files, two files for the four alternatives and nine LaTeX tables. It includes entrant and falsification checks. Use these starting points.

| Question | Output underneath run/ |
| --- | --- |
| Is the Dst versus wind difference mostly on incomplete data? | `base/scores/storm/risks.csv`, `storm/matched.csv` and `storm/mix.csv` under that same score directory |
| Does adding the current radio prediction help more than it beats a simple rule? | `base/scores/radio/identity.csv` and `base/scores/stress/intervals.csv` |
| How many delayed reports could reverse the ranking? | `base/delivery/bounds.csv`, with feasible schedules in `base/delivery/examples.csv` |
| What is left after the competing update? | `second/scores.csv`, `second/intervals.csv`, `second/paired-effects.tex` and `second/paired-rows.json` |
| Which report supplied each input? | `base/scores/menu/sources.csv` and the fold-specific files under `base/scores/views` |
| How do I regenerate the two conditional figures? | Use Matplotlib 3.9.4 and run `python -B run/tools/elements.py run/base/scores run/base/delivery plots`. |

## Enter a predictor

After the full replay run

```sh
python -B run/base/source/experiments/increment/demonstrate.py run/base/scores/views example
```

Copy `run/base/source/experiments/increment/example.py` outside the archive, change the prediction rule, then add `--model path/to/your.py` to the command with a fresh result folder. Run trusted code only. The driver launches one process per arm and split. Each receives a training table, an unlabelled test table and a task definition. The extra field is the prediction minus the current observation. All missing pairs have a defined fallback. The scorer requires every key and checks the declared cutoff against the input times and the deadline. The driver cannot certify honest behavior by untrusted code. [Input and output contract](https://github.com/ZubinZhou/SpaceWx-Bench/tree/5bab268e549e43200d859f7eda7a390184861538/experiments/increment).

## Read the four scores

Each row compares fixed alternatives on one roster. Smaller is better. The scores O, A, B and AB denote base, first input, second input and both inputs. In D2, O retains the 48 h history. A adds Dst and B adds wind for the 24 h decision. Event losses are in thousandths of Brier score. The two point outcomes use RMSE. Coverage refers to the two 24-hour histories. It is diagnostic only. A routing policy cannot inspect future gaps.

In D6, O uses measured flux history. A adds earlier predictions for this target and B adds the current prediction. For model H the four columns use H, P, H+ and P+. For model G they use G, Q, G+ and Q+. The flag for the current pair controls the shared fallback in every arm. At 69 h there is no earlier same-target prediction, so the A contrasts are structural zeros. These cases are shown in the score file and excluded from the new interval family. Their current-field uncertainty is in the earlier stress study.

For example, find the complete D2 tree occupancy row for 1975–2025. The two single additions have almost equal average loss. Compare AB with each of them. Both differences are negative. At 21 h with H the analogous D6 comparison gives a measurable reduction when admitting the current prediction after the older ones. Reversing that order leaves an uncertain gain from the older ones. Lines for all conditions and all seven changes, with the sensitivity to removing individual years, are released. The joint intervals cover one family, block length and alignment at a time. The estimates are retrospective. They do not establish independence, a physical mechanism or the value of a backup when the current report is missing.

## Independent calculation and reuse

- `pairs.py` reads the locked score panel and prediction files. The functions `average`, `differences` and `intervals` can also be imported for four services on another common schedule. The last dimension is ordered O, A, B, AB. See `test_pairs.py` for small examples. Never pool different verification keys as if they were shared.
- `check_pairs.py` reads the earlier annual D2 [stratum table](https://github.com/ZubinZhou/SpaceWx-Bench/blob/501c7b17aa15189dec5933f57c3cdd792c2647d8/companions/refresh/results/metrics/strata.csv) and rebuilds the sums from displayed means. D6 absolute errors use integer arithmetic in units of 1e-10 sfu. A separate calculation weights individual dates and checks the reported contrasts and joint bands. The tolerances allow rounding of the older table. Both paths use the same archives and draws.
- To rebuild the delivery file from a source checkout, run `python -B reproduce/paired/prepare.py SpaceWx-Bench-Conditional.zip strata.csv SpaceWx-Bench-Paired.zip` with the published files. The earlier [Conditional kit](https://github.com/ZubinZhou/SpaceWx-Bench/tree/501c7b17aa15189dec5933f57c3cdd792c2647d8/companions/increment/conditional) retains its separate instructions. ZIP compression can differ across zlib versions.

MIT applies to software. Data remain subject to their original terms. Credit NASA SPDF OMNI2 and instrument contributors, WDC for Geomagnetism Kyoto, the Penticton observers and NOAA SWPC with NCEI and IEM. See the source acknowledgments in the inner materials. No live service or autonomous warning is implied.
