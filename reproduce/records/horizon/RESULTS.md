# How much does the intended use of a forecast change the answer?

[Start](README.md) · [Design and known results](DESIGN.md) · [Later illustrations](NOTES.md) · [Methods](METHODS.md) · [Full tables](FILES.md)

All effects below are paired historical gains in mean absolute error. Positive favors the update. A strict guarantee concerns every allowed missing set on the recorded calendar. Reused periods, neighboring budgets, clocks and rosters overlap. Counts are descriptive. They have no interpretation as independent trials, failure rates or probabilities of future improvement.

## Average improvement and individual use

The US 2024–September 2026 complete roster has 981 reports and 2,943 scored uses. At most 98 reports may be missing. With the same fixed rule, reference and reports, two users can reach different decisions.

| Recovery | Equal weights | Short gets double | Short gets triple | First tie on the path toward 21 h |
|---|---:|---:|---:|---:|
| By next decision (T) | +0.16565 | +0.11264 | +0.07431 | 868/1157 = 75.02% |
| Permanent loss (P) | +0.07832 | +0.02701 | −0.02701 | 1219/2207 = 55.23% |

Gains are in sfu. Ratios of 2,1,1 and 3,1,1 illustrate the full boundary after it was computed. On the verified calendar the two cutoffs are 73.90% and 53.40%. There, the three-to-one illustration gives +0.06504 and −0.03655. The changes near zero are small in physical units. At P even equal weighting cannot guarantee a gain exceeding 0.1 sfu on the complete roster.

At P the individual worst means on the complete roster are −0.392, −0.058 and +0.045 sfu. Their average is −0.135 sfu. They use incompatible missing sets. One common set leaves at least +0.078 sfu in the pool. Combining the pooled and worst-lead minima suggests that moving 16.65% of equal weight toward the short lead could suffice to lose the guarantee. The first actual tie requires moving **32.85%**, giving a final 21 h weight of **55.23%**. The 98-date witness has signed totals of −494, +353 and +866 half-sfu. The dot product with (1219, 494, 494) is exactly zero. At 45 h the corresponding final weight is 83.08%. The pools, the single leads and the weights solve different questions.

### Complete fixed-rule grid

Across five periods × six rates, 13 of 30 cells pass at the default weights under either recovery rule. Nine pass for every possible distribution over leads. The following four pass for some weights only. All other 17 fail for **every** weight, verified by explicit half spaces. Each roster has the same three counts. The pooled versus individual split and the short-first pattern were visible before this extension. They motivated the continuous calculation. A different prior observation, one recovery-sensitive cell in 90 single-lead tests on each roster, is also retained.

| Archive | Rate | First critical lead | T final share, triples | P final share, triples | T final share, calendar | P final share, calendar |
|---|---:|---:|---:|---:|---:|---:|
| Belgium 2013 onward | 5% | 7 h | 82.98% | 80.65% | 82.58% | 80.25% |
| US 2015–22 | 1% | 21 h | 88.40% | 75.13% | 88.24% | 74.89% |
| US 2024 onward | 5% | 21 h | 96.74% | 85.19% | 96.33% | 84.59% |
| US 2024 onward | 10% | 21 h | 75.02% | 55.23% | 73.90% | 53.40% |

Each percentage is the final weight when starting equally and reallocating toward the first critical lead. Other ratios can have other thresholds. Use exact values in the witness tables to test equality.

### Scope beyond one rule

Complete triples, all rates. The mixed column counts default passes that fail at least one individual lead. The last column counts cases where averaging independently minimized scores would lose a valid default guarantee.

| Comparisons | Cells | Default passes | Mixed | Short critical among mixed | Lost by separate minima |
|---|---:|---:|---:|---:|---:|
| Direction vs persistence, T | 30 | 13 | 4 | 4 | 0 |
| Direction vs persistence, P | 30 | 13 | 4 | 4 | 2 |
| Six other fixed comparisons, T | 180 | 67 | 27 | 25 | 3 |
| Six other fixed comparisons, P | 180 | 63 | 25 | 24 | 1 |
| Eight US fitted comparisons to persistence, T | 144 | 24 | 18 | 18 | 0 |
| Four US fitted feature increments, T | 72 | 44 | 8 | 5 | 5 |

The corresponding fitted short-critical count for the four increments is seven on the verified calendar. Absolute improvement and incremental feature value can disagree. The fitted comparisons retain duplicate long-lead predictions when an older forecast is unavailable.

## Why does the short lead cross first?

The shortest lead begins with less improvement in all ten comparisons to a longer lead. At the first short crossing under P it has suffered **less absolute damage** per use in nine. If every lead is instead allowed to lose the same absolute amount, set to the initial pooled mean, the longer lead reaches it first in all ten comparisons. For T the longer lead reaches it first in eight and the shortest never reaches that amount in two. This does not establish a causal physical explanation. It rules out reading the first crossing alone as evidence of unusually large short-lead damage.

| Decision panel | Initial gains short, middle, long (sfu) | P first nonpositive | P first at common allowance |
|---|---|---|---|
| N96 | 0.154, 0.502, 0.768 | 99, 209, 239 | 589, 193, 119 |
| B01 | 0.173, 0.462, 0.600 | 58, 102, 99 | 256, 85, 54 |
| B13 | 0.264, 0.614, 0.767 | 158, 249, 232 | 659, 206, 137 |
| N15 | 0.040, 0.263, 0.408 | 2, 55, 81 | 135, 45, 33 |
| N24 | 0.245, 1.119, 1.591 | 23, 91, 103 | 256, 76, 50 |

For example, the 68-report difference between first crossings at 21 h and 45 h in N24 comprises +57 from the surplus fraction, +17 from the distribution of positive gains and −6 from the additional history effect. The signed decomposition uses both replacement orders. Individual components can have opposite signs. With the six fixed alternatives under P, 20 of 60 lead pairs belong to panels lacking an initial all-lead advantage. Of the remaining 40 pairs, short crosses first in 39. After equalization 32 have the longer lead first and eight tie. For the 36 fitted US comparisons only 16 start positive at all three leads. Of their 32 lead pairs, 30 have the short crossing first, and 28 have a longer lead first under equalization. Four short leads never reach the common amount.

### Time sensitivity

Of 48 complete decision years, 17 start without a strict advantage on all leads. Among the other 31, the short lead crosses first in 24 under P and 23 under T. Under P seven have another lead first. Under T seven have another first and one ties. Removing one complete year from its own panel leaves 47 short-first cases, with N15 lacking an initial guarantee after 2015 is removed. The individual years and the much longer leave-year-out records answer different questions. Ten additional boundary years include two with no complete triple. All are in the tables.

Simultaneous 95% perturbation bands for the ten initial gaps have upper ends below zero on 10, 9 and 8 comparisons with 28-day, 56-day and year blocks respectively. B01 accounts for the exceptions. In N24, dropping 2025 leaves the 60% short-weight example positive under P, while dropping 2024 leaves it negative. Dropping the partial 2026 record also reverses the 50% example. The numerical cutoffs cannot be transported as constants.

## Second domain

For 2022–25 British demand, use the most recent batch versus the protected previous one. With at most 14 permanently unavailable batches, the worst pooled gain across twelve leads is +10.95 MW. The average of separately minimized leads is −2.66 MW. At day +12 the minimum is −60.00 MW. The first tie toward that lead is at a 24.87% final weight, up from 8.33%. Under any completion of the four unverified peaks the pooled minimum is at least +3.03 MW while the +12 minimum is at most −52.42 MW. These bounds concern the signs. They do not pin the exact weight after adding labels.

Restricting to +2 through +12 and runs of at most two removes emergency use. At 14 permanent losses the pooled minimum is +46.34 MW and the +12 minimum −9.15 MW. The corresponding conservative limits are +44.88 MW and −8.33 MW. The external record supports preserving joint effects. Its critical lead is late. An independent use of a protected older forecast is part of this comparison. Other failure contracts can change the answer.

## What changed on later verification?

Maximize the smallest lead margin instead of the pooled margin in validation. The later differences below are relative to the pooled selector, computed at each method's worst test set. Cells include all ties and all six rates. The US rows pool three clocks and two sources of earlier feedback. They share many targets and decisions. GB uses twelve quarterly choices per rate.

| Subsequent evaluation | Changes in validation decisions | Worst lead better / tied / worse | Pool better / tied / worse | Nominal better / tied / worse |
|---|---:|---:|---:|---:|
| US, T | 36/168 | 11 / 22 / 3 | 7 / 22 / 7 | 3 / 22 / 11 |
| GB, T | 55/72 | 4 / 1 / 1 | 0 / 1 / 5 | 0 / 1 / 5 |
| GB, P | 19/72 | 0 / 4 / 2 | 0 / 4 / 2 | 0 / 4 / 2 |

On the archive-aware recent US clock at 5%, initialization selects persistence in 2024. The pooled selector then chooses direction for 2025 and 2026. The weakest-lead selector keeps persistence. It avoids a −0.052 sfu worst lead while sacrificing +0.153 sfu pooled and +0.565 sfu nominal improvement. On every common missing set the pooled choice gains at least +0.153 sfu more in the pool. Excluding initialization and recalculating the budget changes 49 to 31 reports. Direction then also guarantees +0.023 sfu at its weakest lead. A fixed direction rule already achieves +0.474 sfu worst pooled gain over the full calendar. The separate lead choices give +0.176 sfu and tie the reference on their weakest lead. These checks preclude an adoption recommendation.

For GB at 5% under T, choosing for the weakest lead instead of the pool gains 8.23 MW there and sacrifices 33.95 MW in worst pooled performance. Under P both selectors keep the reference at this rate. The fixed midpoint still gains +20.07 MW in the pool under P, while its weakest lead loses 74.50 MW. Optimizing a stated lead, relative to pooled selection, helps on that lead in 28 of 108 US combinations (72 tied, eight worse), 31 of 72 GB T combinations (26 tied, 15 worse) and six of 72 GB P combinations (55 tied, 11 worse). For the same lead, selecting separately produces that same prediction. Shared outcomes and repeated clocks preclude treating these as independent trials.

We fixed the design and sealed earlier-feedback choices before calculating new test costs. Earlier publications, the archives, the aggregate grid and the initial observation about the short lead predate the design. No new service receipt evidence or previously unseen period is claimed.
