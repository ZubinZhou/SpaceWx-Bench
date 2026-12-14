# What if a missing bulletin were found?

Compare two deadlines for the same targets under one or two losses. Every file has a fixed scheduled slot. A retained file has a known availability time and a fixed value for every target it addresses. An absent file can stay absent or become available at a single time at or after its slot. Its values may vary within supplied intervals. The question is how many files must be found to attain each **strict** combination of loss signs.

## Work a counterexample by hand

Open [example.json](example.json). Both decisions use a backup until a file becomes eligible. The earlier deadline is 1, the later deadline is 3. A retained value of 4 becomes available for the field forecast at time 2. For that target the observed value is 0. For the event it is 1.

The missing file is scheduled at 0. It could supply both forecasts.

* For field absolute error to **increase**, the earlier decision has to use a value below 4. Only a file present by time 1 could provide it. Otherwise the loss goes from 5 to 4.
* For event squared error to **decrease**, the missing file has to arrive after time 1 and by time 3. An on-time file supplies both decisions with the same number.

So the two signs `[1,-1]` are impossible together. Paying for a single file and allowing a different arrival per task would incorrectly permit them.

Run these commands at the repository root, with new output filenames.

```sh
python -IBS benchmark/archive_bounds.py examples/archive-timing/example.json --budget 1 --out common.json
python -IBS benchmark/archive_bounds.py examples/archive-timing/example.json --budget 1 --separate-clocks --out relaxed.json
```

## Describe another archive

Write a JSON object. Preserve the order of `tasks` when reading sign vectors. All times and scaled quantities are integers. A unit can be seconds or an index in a single ordered calendar. Use one time base.

| Field | Interpretation |
|---|---|
| `tasks` | One or two names, each with `loss` equal to `absolute` or `squared` and a positive integer `scale` |
| `files` | Identifiers mapped to `[scheduled,available]`. Use `null` as the second entry if the file is missing |
| `targets` | A list of different scored cells. Supply a globally unique `id`, `task`, decision times `early` and `late`, target start `at`, outcome `y`, `backup` and `versions` |
| `versions` | A map from applicable file identifiers to fixed integers for known files, or inclusive integer ranges `[lo,hi]` for missing files |

Use `0 ≤ early < late < at`. Availability is inclusive. Among files available by the deadline, select the latest scheduled one. Tied nominal slots for a target are rejected. If a reported time predates the nominal slot and early use is disallowed, set availability to the maximum of those two times. Omit a file from a target only if it does not address that target. The backup is fixed at both decisions. The same cell supplied by one file has one value. Other cells have independent ranges. Using more than one row to represent the same uncertain forecast would violate this assumption.

The contrast is mean loss at the later decision minus mean loss at the earlier one. Negative favors the later decision, positive favors the earlier. Zero favors neither. In the output divide each signed integer loss sum in a certificate by its own `denominators` entry. An absent minimum excludes only budgets up to the supplied cap. An empty arrival map means the original records suffice. A relaxed clock value of −1 means that a task never sees the file. All completions are constructed with hindsight. They describe possible histories and carry no likelihood.

## How the computation works

Each file can be absent or arrive at a relevant deadline. Moving an arrival forward to the next such deadline leaves all binary availability tests unchanged. For a fixed delivery assignment, use the same selected value at both decisions when the source is unchanged. Otherwise the nearest and farthest allowed integers from the label attain the two loss extrema. The attainable endpoints for the two distinct tasks can be chosen independently given these times.

Process the target rows by increasing start time. Track the remaining shared files, the number paid for and a frontier of pairs of oriented sums. At equal cost and with identical remaining decisions, discard a pair dominated in both coordinates. Do this once per sign pair. Retain each surviving witness. If two partial schedules give the same newest assigned source for every future decision, they can be merged. Later assignments can only replace that source with a newer one. Each merge preserves all attainable strict order tests. The code replays positive certificates using literal arrival times and values.

Runtime depends on the number of simultaneous file choices and the number of nondominated pairs. It can grow exponentially. The command rejects more than 200,000 simultaneous transitions before budget pruning, or a budget above 1,024. A long calendar with few overlapping files is much easier than one dense group. There is no general polynomial-time guarantee.

For a real input, run `python -IBS experiments/kp/shared.py case.json --export --period 2026 --product gfz --domain full --edge 2`. The edge compares cycles 3 and 2. Use `case.json` and budget 2 in the solver. See [design](../../experiments/kp/shared.md) for the two scales, restricted scenario and dated verification products.
