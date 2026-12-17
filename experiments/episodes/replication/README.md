# Dst history and input representation

Can repeating the most recent observed Dst in the time series help more than supplying the other 23 hourly readings? This alternate-period test uses final OMNI2 Dst under simulated access. These dates had been used for other questions. The [design](PLAN.md) precedes these fits. All intervals condition on fixed fits and calendar years.

Run `python summary.py` in this directory with NumPy. It reproduces [scores](levels.csv), [paired intervals](contrasts.csv) and [alerts](alarm_summary.csv) from block totals. Models are trained separately. S already includes the latest Dst and summaries. M changes only the final accessibility indicators with the standardized value held at zero. L repeats the known reading in that position. H adds the remaining 23 hours. Neural probabilities are averaged across seeds before scoring.

Across 11,592 issues in 2001–04, the primary contrast (S−L)−(L−H) in Brier loss × 1,000 for any disturbance is +4.21 for the temporal convolution, −4.20 for the GRU and +0.27 for the joint MLP. Positive favors the repeated value. The first two intervals exclude zero in opposite directions. The three models differ in architecture, parameter count and optimization dynamics. The direct between-model contrasts are post hoc. No general ranking of information value follows. For earlier warning, see the 122 onsets with a 6–30 h opportunity and at least 18 h of notice. In the equal-burden comparison, each service has 528 false issues. This uses test outcomes for matching. The prior-year calibration is a separate historical test.

The family labels in contrasts.csv distinguish the three primary comparisons, other overall comparisons, state groups, warnings and six post hoc interactions. SL, SM, ML and LH subtract the second loss from the first. TS-H subtracts full-network loss from summary-tree loss. Warning changes compare H against the named view in percentage points. Empty interval bounds indicate a degenerate bootstrap contrast. For equal burden, rankings are fixed during block resampling. State groups use the last 24 visible bins. Quiet means no disturbance in those bins, recovered means earlier activity with a clear last bin. Rolling opportunities are merged by onset within year. The result concerns forecasting with specific trained models, without a physical memory estimate.

## Refit from matching files

Set OMNI to a local folder with the matching OMNI2 yearly files for 1988–2004 from NASA SPDF. See years.json for SHA256 and the project source inventory for credit and terms. Use a clean directory for fits, Python 3.10, NumPy 2.2.6, scikit-learn 1.7.2 and PyTorch 2.5.1 with CUDA. Use a single visible GPU per process. Set OMP_NUM_THREADS, MKL_NUM_THREADS and OPENBLAS_NUM_THREADS to 1. The numerical run used three A10s, one per seed. Derived predictions and raw inputs remain local.

~~~sh
python run.py check
python run.py 0
python run.py 11
python run.py 37
python run.py 71
python grade.py
python summary.py
~~~

The tree job is 0. The other three are matched neural runs. The grading step verifies all 190 fit receipts and checkpoint hashes, checks labels by direct scans, then replaces the aggregate CSV files. Keep an untouched copy for comparison. Different systems may give different floating-point results.
