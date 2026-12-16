# What can a forecast archive answer after users change priorities?

[Start](README.md) · [Use the scorer](SCORING.md) · [Results](RESULTS.md)

## Two services with identical published scores

Three releases each serve two leads. The numbers below are gains in absolute error relative to the reference. Losing a release sets its gains to zero. The examples are constructed for identification, with no sampling interpretation. Any such gain can be realized by a sufficiently large common reference error and a nonnegative candidate error.

| Release | A short | A long | B short | B long | Sum in either service |
|---|---:|---:|---:|---:|---:|
| 1 | −2 | 2 | 1 | −1 | 0 |
| 2 | 1 | 3 | 2 | 2 | 4 |
| 3 | 2 | −1 | −2 | 3 | 1 |

Each column for A is a permutation of the corresponding column for B. Each **named** report has exactly the same total gain under both services. Therefore every pooled score on every named subset agrees. Every individual lead's worst score at every budget agrees too. At budgets 0, 1, 2, 3 the remaining worst totals are respectively (5, 1, 0, 0) for the pool, (1, −1, −2, −2) for short and (4, 1, −1, −1) for long. Negative gains need never be removed.

Allow one loss. Give short three times the importance of long. After losing release 2 the remaining vectors are (0, 1) in A and (−1, 2) in B. This is a worst case for both. Their weighted gains per scheduled use are +1/12 and −1/12. The first failing short weight is 5/6 in A and 2/3 in B. The actual pairings matter even after every pooled outage result has been retained. See [one.csv](examples/one.csv) and [two.csv](examples/two.csv).

### The discrepancy need not be small

For an integer d ≥ 2 let m = d² and c = (1−d)/2. In the table replace the three rows of A by (−m, m+c), (m−d, m+d+c), (m, d−m+c). Use (m−d, d−m+c), (m, m+c), (−m, m+d+c) in B. The row sums are c, 2m+c and d+c in both. The column multisets still match. At most one loss leaves a minimum pooled total of d+2c = 1, and a minimum long total of 1. Only removal of the largest short entry can give a negative short total, −d. In that case the pooled total is 2(m+c) for A and 1 for B. Starting from equal weights, the smallest fractions redistributed toward short are (m+c)/(m+c+d) and 1/(1+2d). They approach one and zero. The final shares approach one and one half. Scaling all gains by the same positive constant leaves the comparison unchanged. The simple integer table above is a separate illustration.

## What would suffice?

For a missing set S of at most k releases, write g(S) for the vector of lead means, signed so that positive is better. The admissible sets and scored uses are fixed before choosing weights. Let w be any nonnegative vector summing to one. The worst score is the minimum of w · g(S). Each w asks for one supporting value of the set of attainable vectors.

For a fixed comparison, budget and loss, all such scores are determined exactly by the convex hull of the attainable vectors plus the nonnegative orthant. Taking convex combinations leaves a linear minimum unchanged and adding nonnegative vectors cannot reduce a nonnegative weighted score. Conversely, if two such closed convex sets differ, separate a point of one from the other strictly. The separating linear functional in the minimization direction must have nonnegative coefficients because the other set is closed under nonnegative displacements. Normalize it to sum to one. The two minima then differ. For strict signs alone one can retain the intersection of the corresponding open half spaces in the weight simplex. Reproducing a specified outage or changing the fallback generally requires more information. The benchmark retains the dated alternatives and links.

## Three different claims

Write w₀ for verified-use weights, nₕ / N, and rₕ for the worst mean gain on lead h. Define

* M as the worst value of w₀ · g(S) under **one** permitted missing set.
* A as the weighted average of rₕ. Its components can use different sets.
* U as the smallest rₕ. A strictly positive U guarantees improvement under every choice of weights, including any single lead.

M ≥ A ≥ U follows by applying each lower bound before averaging. The gap M−A measures the cost of relaxing the one-set requirement. Equality holds exactly when there is a common minimizer for all positive-weight leads. A−U measures how far the weighted average of lead minima lies above the lowest. Neither gap is an effect estimate for an outage process.

## How far can priorities move?

Let m(S) = w₀ · g(S). Start with M > 0 and U ≤ 0. Redistribute a fraction f of w₀ to any other distribution v. For a fixed S, minimizing over v puts all moved mass on a least favorable lead. For a particular lead h and set with gₕ(S) ≤ 0 the first tie occurs at

```text
f(S,h) = m(S) / (m(S) − gₕ(S)).
```

The minimum over these sets gives the exact fraction toward h. The minimum over h is the first fraction that can fail in any direction. A final lead weight is w₀ₕ + f(1−w₀ₕ). Below that critical fraction every redistribution passes. At the boundary at least one direction ties. A different redistribution of the same size can still pass. This is a contamination fraction, not an unrestricted distance between two weight vectors. If M ≤ 0 the default has already failed. If U > 0 every weight passes. A lower bound M/(M−U) combines separate worst cases and can understate the actual tolerance.

### Exact calculation

Start with a feasible witness minimizing lead h. Compute its tie fraction and minimize the resulting weighted objective over all allowed sets. A value of zero proves the boundary. A negative value gives a new witness with a strictly smaller tie fraction, since every set starts positive. The finite search terminates. This adapts the parametric principle of [Dinkelbach (1967)](https://doi.org/10.1287/mnsc.13.7.492). The proof requires positivity only at the starting weights. Use the same construction after subtracting a user-specified floor from each lead gain.

In integer sums p for all leads and t for lead h, the default-weight fraction is p nₕ / (p nₕ − t N). The sign oracle uses the sum weighted by −t with an extra p on lead h. The independent implementation optimizes at the published rational boundary from scratch and replays the witness. This also tests for silent floating-point ties.

### Entire three-lead map

For the five direction panels at each rate, start with the full closed triangle. Query each remaining vertex. A negative result supplies a half space to intersect with the polygon. Each cut removes an infeasible vertex and there are finitely many missing sets. If all vertices are nonnegative, linearity certifies their convex hull. The strict test also checks the relative interiors of all faces, including original edges and the full triangle. A linear function nonnegative on a face that vanishes at a relative interior point vanishes on that whole face. A collapsed polygon cannot contain a strictly feasible weight, since strict feasibility gives a relatively open neighborhood in the original triangle. The checker independently intersects all pairs of active planes, replays the cuts and checks supporting scores. Stored cuts certify the sign for every point. The worst numerical value at a user-chosen point still requires the score oracle.

### Scope and antecedents

[Multi-horizon forecast comparison](https://doi.org/10.1080/07350015.2019.1620074) and [uniform superior predictive ability](https://doi.org/10.1080/07350015.2025.2569479) concern statistical comparisons across horizons. [Weight stability intervals](https://doi.org/10.1016/j.eswa.2025.128460) already quantify sensitivity in multicriteria ranking. Here an adversary may remove a shared, dated release, change later forecasts and choose a different set as priorities change. Our contribution is the information test, matched release records, exact finite-record queries and reproducible evidence. The optimization primitives, linear scalarization and distinction between average and uniform improvement have earlier precedents.
