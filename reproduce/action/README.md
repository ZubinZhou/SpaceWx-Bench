# SpaceWx-Bench · What Does a Forecast Update Add?

[Preview PDF](https://github.com/ZubinZhou/SpaceWx-Bench/blob/9eeba854b08271dbf042b1e19d13481dd623330c/companions/action/paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable Overleaf archive](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/9eeba854b08271dbf042b1e19d13481dd623330c/companions/action/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [One complete ZIP](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/9eeba854b08271dbf042b1e19d13481dd623330c/companions/action/paper/SpaceWx-Bench-KDD.zip) · [Hashes and checks](RELEASE-20261215.md) · [Sources and permissions](kit/SOURCES.md)

The [public recovery record](recovery.json) covers both independent rebuilds from published components and a fresh replay from those components. The [code](https://github.com/ZubinZhou/SpaceWx-Bench/tree/773393e146ae7e29a873139ae2b0727ca8c41801/reproduce/action/kit) and [matching materials](https://github.com/ZubinZhou/SpaceWx-Bench/tree/9eeba854b08271dbf042b1e19d13481dd623330c/companions/action/paper) refer to the exact checked edition.

## Choose the smallest test that answers your question

| Question | Start here | Requirements |
|---|---|---|
| How can a decision reverse with exactly the same paired errors? | [Two-file demonstration](kit/README.md) and [witness checker](kit/verify_matching.py) | Standard library |
| Do my reports have the same ambiguity? | Supply a rectangular table of paired loss changes to [matching.py](kit/matching.py). Use [bundle.py](../../experiments/action/bundle.py) to allow incomplete rows or immune files. | Standard library |
| What if I already have predictions? | [Submit an update](../../experiments/action/PARTICIPANT.md) or [reselect bulletin versions](../../experiments/audit/PARTICIPANT.md) | Standard library |
| Can I recover the paper results offline? | [Full instructions](kit/README.md) and the [claim-to-file map](kit/EVIDENCE.md) | Standard library for audit, two pinned wheels for numerical replay |
| Do I need original data? | [Coverage and edition limits](../COVERAGE.md), [provider terms](kit/SOURCES.md) | New fits or changed inputs on restricted series need the relevant providers and versions |

![Two files with gains 3 and minus 1 in both columns. Their pairing changes the worst average after a single late file from plus one half to minus one half.](figures/two-files.png)

## Read the paper and rerun it

1. Check the downloaded `SpaceWx-Bench-KDD.zip` against `8a6f4a88fb8db52d344452f394e09d9145ea6f7d98471cc808bc7b109bc8fa76` (SHA-256). Extract the outermost layer to a short directory. Use the paper and source there. Its nested archives preserve earlier editions exactly.
2. Open `Start-here.html` offline. Compare the scheduled service with the complete three-lead records. Move the budget between 196 and 219 in the recent monthly example. The recorded links protect a positive gain. Without them, some matching can erase it.
3. On CPython 3.11 run `python -IBS quick.py` for the recent numerical example and `python -IBS check.py out` for the integrated audit. Inspect `out/complete.json` and `out/matching/`. Each witness identifies every source loss. Zero gain and an unscheduled use are different.
4. For a numerical replay, install the [two hash-locked packages](kit/requirements.txt) as described in [the instructions](kit/README.md). Run `python -IB check.py rerun --mode replay`. Compare `rerun/complete.json` with [the cold starts](cold-start.json).
5. For just the new study use the [smaller archive](https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/425a7799814a8061468a4c4bcdcb82a35510a338/companions/action/SpaceWx-Bench-Action.zip) and [pinned instructions](https://github.com/ZubinZhou/SpaceWx-Bench/blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/README.md). For the optional cross-language test use [the AWK participant](kit/forecast.awk) with [the integration check](kit/check_entry.py).

## Limits that change the interpretation

The primary comparison tests adding the issued forecast to the same model. Its augmented version still trails a simple reading in the recent pooled point estimate. An illustrative independent rule gives identical erasure thresholds with and without sharing. The two strategies for selecting a rule under delay also agree on every recent post-initialization choice. Even a decisive difference for one claim may leave a different decision unchanged.

Earlier and recent periods are historical stress tests. The earlier period assumes printed issue times. Deleting blocks or changing years removes a stronger ten-ranking example. Neither version timestamps nor public web captures establish delivery at a subscriber. The toolkit retains changed versions, unavailable records, negative examples and a [correction to a design conjecture](https://github.com/ZubinZhou/SpaceWx-Bench/blob/201813e7206168364f378347103df1b48e67fda5/experiments/action/ERRATUM.md).

See the [original studies](../README.md), the [preceding article](https://github.com/ZubinZhou/SpaceWx-Bench/blob/c5e5ed174986b172807bd60571cfe58f1da08859/reproduce/audit/README.md) and the [previous result package](https://github.com/ZubinZhou/SpaceWx-Bench/tree/26196786edba3564ddf8366a3183378a9ada89e0/companions/audit/paper). This edition is a draft with a pending byline. It has no submission or acceptance status.
