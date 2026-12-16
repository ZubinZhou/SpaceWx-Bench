# Bring one prediction rule and check the grader

Run these commands from the **repository root**, in a CPython 3.11 environment with the [pinned NumPy wheel](../../experiments/linked/requirements.txt) installed. Use short, fresh output paths. No account, data request or GPU is involved. The small numerical kit in the downloads contains the participant interface. This additional independent reader is supplied with the repository.

~~~sh
python -m pip install --require-hashes -r experiments/linked/requirements.txt
python -B examples/kp-client/run.py trial
~~~

The [diagnostic participant](half.py) averages a classifier probability and a binary indication from a bulletin. Without a report it keeps the classifier's value. Read `trial/entrant/report.csv`. For the 2025 header clock at 24 h the reference has Brier loss × 1,000 of 53.04122242. The mixture has 54.21839871. The negative gain is intentional. In `stress.csv`, find the worst shared gain and a list of missing reports at each cap.

The [reader](verify.py) imports no benchmark or numerical library. It reads the issued predictions, checks file hashes and reconstructs each eligible list from the pinned source tables, including every surviving backup. It computes Brier losses and solves the same 48 budget problems in reverse order using local tables of every survival pattern. It checks the reported minima and replays the supplied witnesses. Its separate `--half` mode also reconstructs every prediction of the example. This is a project-internal consistency test, not a claim of independent adoption.

## Replace the model

Copy `half.py` to a new file named `candidate.py`. For example, keep your own fitted weight in the object returned by `fit(rows)`. Return one probability from `predict(row, state)`. A missing forecast uses the empty string. Zero is a valid forecast. See the [contract](../../experiments/linked/README.md) and the [fitted example](../../experiments/linked/example/participant.py). Only run trusted local code.

~~~sh
python -B examples/kp-client/run.py another --model candidate.py
~~~

To check a graded directory again, use the digest printed **before grading**. Substitute the literal digest in the following command. Add `--half` only for the diagnostic prediction rule. For a custom rule the reader checks the scores and cutoffs against your frozen predictions. It cannot establish how outside code chose them.

~~~sh
python -IBS examples/kp-client/verify.py another ISSUED_SHA256
~~~

The public inputs and labels permit retrospective audits. A hash cannot prevent a modeler from consulting the public results. Credit the [data providers](../../experiments/linked/CREDIT.md) in any use.
