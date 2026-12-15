# Test your own forecasts under common report delays

This is a bridge from the chronological F10.7 scorer to the joint timing checker. It uses forecasts already issued by a participant. The archive supplies dated reports, eligibility masks, release identifiers and verification. No raw upstream download is needed.

## Before using the adapter

Start with the unpacked [article download](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/joint/paper). Run the numerical replay once, as described in [README.md](README.md). Commands below assume you named the output `run`. Use a short writable path, CPython 3.11 and a fresh destination for every command. The example files and the executable checks are included. The four demonstration proofs work offline.

Use `--fixed` only if the fitted rule is fixed within a fold and depends on the supplied row alone. A subprocess can remember past inputs. The driver cannot tell whether it does. A rule that updates after seeing a test row, reads a later observation from outside the driver, uses actual arrival times as predictors or changes its training archive under delays needs another design. An attestation cannot make these inputs valid.

* Both arms see the same availability and the latest reported reading `x`. The plus arm alone sees `step`, the change from `x` in the issued prediction. Older guidance is either withheld from both or supplied to both.
* On each of the 21 missing pairs per lead output the prescribed `x` exactly. Return one row for every request, before the next input. Train only with the training message. Read the [stream protocol](https://github.com/ZubinZhou/SpaceWx-Bench/tree/ed2595ef466cc03c2fab6e33ce18bce2069d6163/reproduce/radio_stream) for fields and timing.
* Here the extra delay cap is 3,542 seconds. Every susceptible report is current at its one ambiguous deadline. At other decisions it stays eligible or ineligible throughout the allowed range. If it becomes late, both arms fall back together and their loss difference becomes zero. This fact permits exact evaluation from frozen rows. The adapter checks this restriction in the archive. A different cap or service needs a new check and sometimes new predictions.

## Inspect two verified examples

```sh
python -IBS examples.py run/joint/inputs.zip run/cases
python -IBS run/joint/enter.py run/cases/prior/case.json reverse --verify proofs/prior-reverse.json
python -IBS run/joint/enter.py run/cases/prior/case.json protect --verify proofs/prior-protect.json
```

The first command calculates both examples directly from reports and compares all their cost vectors to the submitted predictions. It is independent of the stream application and the proof-checking code in the joint download. The other two commands check supplied witnesses and lower bounds. The replay also exercises `midpoint.py` as a separate external process, checking its predictions and scores against the history-only example.

| Available history | Separate reversal counts at 21, 45 and 69 h | Reverse all | Confirm on time to protect all |
| --- | --- | ---: | ---: |
| Older issues included | 22, 25, 123 | 190 | 378 |
| Observation history only | 2, 67, 123 | 164 | 457 |

The first service starts at `x` plus a quarter of the latest older forecast change, zero if unavailable. The second starts at `x`. The augmented arm adds half the current change to either. The signed MAE gaps have directions +, −, − in both examples. The mixed signs matter. Reversing every sign can improve some comparisons and worsen others. The timing calculation has no sampling interpretation.

A short independent check of the 190 bound is in `run/examples.json`. In half-sfu units, the signed totals are 471, −569 and −2,316. Orient each column so the nominal margin is positive. For strict reversal the required reductions are 472, 570 and 2,317. With weights 33, 1 and 27, the weighted threshold is 78,705. The 189 largest positive weighted reductions sum to only 78,702. The witness in `proofs/prior-reverse.json` attains all thresholds with 190 distinct files. These weights are for the certificate only. No forecast uses them.

## Submit a different fixed rule

Start with `midpoint.py` for a direct worker or copy `run/paired/stream/predict.py` to `mine.py` and replace its `fit(task, train)` function. Return a predictor of one row. Use only trusted code. This is an interface test, with no sandboxing or claim of an unseen period. Keep the submitted prediction and receipt folders intact. To allow earlier issues, adapt your worker to both inputs and omit `--history-only` on the stream command.

```sh
python -IB run/paired/stream/stream.py run/paired/run/replay mine --history-only --model midpoint.py
python -IBS bridge.py mine run/joint/inputs.zip trial_case --fixed
python -IBS run/joint/enter.py trial_case/case.json reverse
```

These commands submit the included standalone worker. Replace `midpoint.py` with your own model when ready. The third line gives individual costs. A tie in `trial_case/entry.json` has no sign to overturn. For an original rule the example proofs will not match. To discover and verify a new proof, install the extra solver wheels from `refit.txt` in the same environment.

```sh
python -m pip install --only-binary=:all: --require-hashes -r refit.txt
python -IB run/joint/enter.py trial_case/case.json reverse --solve my_proof.json
python -IBS run/joint/enter.py trial_case/case.json reverse --verify my_proof.json
```

Repeat with `protect` and a new proof filename for the inverse question. Solver failures are inconclusive. Check for a verified proof before quoting a joint count. For other tasks or mixed Kp and Brier losses, use the general `run/joint/METHOD.md` format. Keep one uncertain file in one decision group, enumerate every admissible change to both arms and keep a separate integer column per loss.
