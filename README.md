# SpaceWx-Bench

**When Do Forecast Updates Help?**

[Paper](paper/SpaceWx-Bench-KDD-2027-preview.pdf) · [Editable source](paper/SpaceWx-Bench-KDD-2027-Overleaf.zip) · [Research questions](experiments/alerts/README.md) · [Six tasks](experiments/decisions/START.md) · [Reproduction](REPRODUCE.md)

Would a second observation improve an existing forecast? Can three forecast horizons survive the same missing bulletin? Do extra detections persist at the same false alarm rate? Compare the same scheduled targets, replace one input and retain its fallback. We provide paired scores, issue records, trained weights and offline tools.

## Try a forecast

Use CPython 3.11 in the repository root. The example uses the standard library.

~~~sh
python -IBS replay.py demo
~~~

Inspect the 36 comparisons in demo/comparison.csv. Change the prediction function using the [model tutorial](experiments/decisions/README.md). For an interactive comparison of user priorities open [Weights.html](paper/Weights.html) locally.

## Check the results

- [Storm onset and presence](experiments/decisions/results/contrast.csv) and [seven models](experiments/models/results/scores.csv)
- [Shared missing reports](experiments/decisions/results/choices.csv) and [scoring interface](scoring/SCORING.md)
- [Warning budgets and spacecraft coverage](experiments/alerts/METHODS.md)
- [Data permissions](SOURCES.md), [bulletin attribution](docs/UPDATE-SOURCES.md), [paper credits](paper/CREDIT.txt) and checksums

These are retrospective tests. Delivery is simulated. Some original observations and prediction arrays cannot be redistributed. Public replay of aggregate comparisons and retraining from provider data have different requirements. See the [task guide](experiments/decisions/START.md) before training.
