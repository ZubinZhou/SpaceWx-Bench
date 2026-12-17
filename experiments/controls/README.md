# Training controls for D4, D5 and joint KP

For new comparisons, start from these controlled inputs. In a checkout or the extracted starter, use Python 3.11 with NumPy and a new output directory.

~~~sh
python experiments/controls/controlled.py D5 --out controlled-flare
python experiments/controls/check.py
~~~

The first command writes train, validation and unlabeled test arrays in `split/`, plus validation choices and official scores in `ridge/`. Replace D5 with D4 or KP. The second checks all 68 [reference scores](scores.csv). For your own model, work from the same root.

~~~python
from experiments.controls.controlled import controlled_split

fold = controlled_split("D5")
x, observed, y = fold.train.x, fold.train.mask, fold.train.y
print(fold.policy, x.shape, fold.val.x.shape, fold.test.x.shape)
assert fold.test.y is None
~~~

Use feature arrays and masks only. Group names and exact decision times identify which clock was simulated. Keep them for scoring. For a clock sensitivity check, repeat the fit with `clock_feature=True`. The standard `spacewx.load_split` and original published weights retain their printed-time assumptions for reproduction.

## What changes

* Two 27 May 2023 bulletins (00:30 and 12:30 UTC) have 5 February 2024 archive modification dates, later than the 1 February training freeze. Earlier contents remain unverified. Hide only the affected numerical input cells in training, retaining every target, issue and label. D4 loses 80 cells on 48 rows, D5 loses 10 on six, and KP loses the selected bulletin value on 15 rows. KP keeps its native score. No alternate bulletin is inserted. The separate main Kp service study already filters retained copies at its own cutoff.
* The stricter clock requires both printed and archive times, allowing five extra minutes. For both D4 and D5 every training row on this clock lacks visible bulletin values, versus about 0.62% of test rows. The default control fixes the last clock column at zero on all three partitions. Zero here is a placeholder across both scoring groups. Keep the original group keys. This isolates the explicit indicator and leaves differences in the actual inputs. Archive time cannot establish receipt.
* On the 16 D5 time comparisons (two years, four cycles and two verifications), the sign of neural minus classical Brier loss changes 12 times with the explicit indicator, once after screening and fixing the indicator. D4 has zero in both. The [refit table](refit_check.csv) includes the four combinations. The two model menus each have six validation candidates. These are overlapping point estimates. The clock control is a sensitivity test, with no guarantee of higher skill.

## Which warnings change?

Under the same 5% validation false-day ceiling, all four flare services keep their intact hit and false dates and all minima remain zero at the 5% file cap. Some interrupted actions change. The 2025 Kp and flare restoration test drops from two pairs to one after screening, with or without the clock feature. The 7 November 00:30 file still restores both warnings. No pair passes in 2026. See [day results](days.csv) and [joint replay](days.json). The two digits give clock feature and screening in that order. The published row uses archived predictions. Other rows refit with the same checkpoints and reset thresholds on validation.

To reproduce the day test, use a full checkout, CPU PyTorch and scikit-learn for fitting, and Python 3.11 with NumPy for grading. The day study uses the second checkpoint per family with MLP seed 17, separately from the menu study. Use fresh output paths.

~~~sh
python experiments/controls/replay_days.py fit day-options.npz
python experiments/controls/replay_days.py grade day-options.npz day-results.csv
~~~

The scoring step verifies the intact and extreme witnesses and replays the joint restoration search. It also writes a JSON file beside the CSV. Results are retrospective. See the repository source inventory for NOAA SWPC, NCEI, GFZ and other source credits.
