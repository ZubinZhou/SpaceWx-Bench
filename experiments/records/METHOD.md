# When do earlier scores suffice?

## Choose the question first

Let a use be a decision at a cutoff for a specified target. Weight uses before scoring. Keep the roster, truth, deterministic rules and availability clocks fixed. A shock removes entire releases, consistently across uses. Let G be the reference error minus candidate error before any shock. Work in sums below. Divide by the number of scored uses for mean error reduction. Let D(S) be the reduction in G if release IDs in S are withheld. A positive D is harm. At budget k, a strict guarantee requires

$$G > \max_{|S|\le k}D(S).$$

The set attaining the maximum is chosen **after verification**. A service cannot choose forecasts with this information. The guarantee is for a finite record and the declared set of shocks. Costs of running a second channel, distributions of failures and actual receipt are separate questions.

| Requested answer | Records sufficient for these fixed losses | Information lost |
|---|---|---|
| Mean gain with no loss | Sum and denominator | All timing and other scenarios |
| Worst gain at each budget, decision-day-only removal with a common fallback | Initial gain, roster size, denominator, sorted positive per-release gains | Names of harmful releases |
| A given set of such removals | Signed total for each release | What would replace an earlier report if it also disappeared |
| Every named scenario of up to k removals for a fixed ordered service | Initial loss and all nonzero coefficients of order at most k, or the ordered records that produce them | Other actions and eligibility rules if only coefficients survive |
| A new model, alternative clock or new metric | Roster, raw dated versions, input history, clocks, verification and fallback contract as needed | A score summary alone cannot in general answer it |

For a purely additive effect, the envelope increments give the sorted positive contributions back, padded with zeros. This is a statement of equivalent information, not a bit count. Retaining target, lead and the schedule identifies the date on a one-release-per-date panel. Opaque file IDs are then unnecessary. Two releases with the same nominal date may require a version key. Grouping by week or month below erases within-bin correspondence of **paired gains**. It does not enforce all the constraints of a raw forecast archive.

## Sorted losses and anonymous summaries

In the earlier solar comparison a late file removes all gains tied to the current file. History is fixed. Summing those signed gains by file makes D additive. Sort descending and take up to k positive entries. For an anonymized table retain a bin and the complete list of gains for each lead in it. Contributions from unverified targets in the GB loss table are zero. To remove j rows from a bin, each column contributes at most the sum of its j largest entries. Align sorted columns within that bin. This attains all j simultaneously. Sort the resulting row totals across bins. This procedure optimizes over the stated permutations. It does not claim any particular alternative permutation was issued. The UK key analogous to a shared solar reading is an already known same-weekday value for the issue date guarded in the same way as the seasonal reserve.

## Once a release can be a backup

Order a use's options from newest to oldest. Exclude ineligible entries. Keep the first occurrence of a repeated ID, stop at the first protected option, and append an always-available terminal if necessary. The fixed losses are $L_1,\ldots,L_{m+1}$. For the first i changeable IDs let $A_i$ be their unordered set. The loss increase for this use equals

$$\sum_{i=1}^m(L_{i+1}-L_i)\,\mathbf 1[A_i\subseteq S].$$

If the first survivor is number j, exactly the increments up to j−1 telescope. Sum signed and weighted increments with the same set A over all uses to obtain $c_A$. Give a comparator that is also exposed the opposite sign. For an oracle answering every **labelled** shock of size at most k, each coefficient with $|A|\le k$ is recoverable in order of increasing size by $c_A=D(A)-\sum_{B\subsetneq A} c_B$, with zero empty coefficient. Conversely these coefficients recover all such queries. Terms can cancel. This proves equivalence for that family of queries. A worst case alone can require less information. The construction uses ordinary [set-function inversion](https://doi.org/10.1287/moor.25.2.157.12225) and is related to [provenance under aggregation](https://doi.org/10.1145/1989284.1989302).

The first k+1 distinct choices (or an earlier terminal) suffice per use. In the worst case removing the first k exposes the next one. A union of saved rows over several leads can already contain that choice. This is why we test a join of all rows before diagnosing missing information. For independent identical permanent failure probability p, linearity gives $\mathbb E[D]=\sum_A c_A p^{|A|}$, including signed coefficients. This probability model is a sensitivity only. A probability p does not constrain the realized count to floor(p n).

## Exact solution for consecutive histories

Index the n exposed publication batches in time order. For an interval of length j ending at i write $c_{i,j}$. When i is lost with a final run of r losses, the new damage is $\sum_{j\le r}c_{i,j}$. Keep a table after each batch indexed by remaining or spent budget and final run length, saturated at the maximum interaction length H. A surviving batch resets that length to zero. A lost batch consumes one unit, extends the run and accrues its price. To limit runs to b, forbid the next loss after b rather than saturating. The optimum for all budgets through K takes $O(n K H)$ operations and $O(KH)$ working space excluding traceback. With a run cap use b in place of H. A second solver partitions a history at its last surviving publication and prices the subsequent run separately. If intervals fail, do not use the interval solver. Small general instances can enumerate subsets and labelled scenarios remain directly queryable.

Under contract T a missed issue returns by the next decision. Contract P removes it permanently throughout the scored period. The protected comparator keeps the last publication strictly before the decision date. In complete years all current releases have an earlier value. Hence T and P give identical nominal predictions and identical answers for **every single removed batch**. They can disagree as soon as a later miss needs a previously lost backup. Sharing the same failures with the lagged comparator is explicitly scored as a third contract.

## A lost release can also change a feature

For a solar use, let i supply today's forecast and reading, and j the reading one, two or three issue days earlier used by the direction rule. Let g be gain with both, and m gain without that earlier reading, when the forecast reduces to the midpoint of today's forecast and reading. If today's release is absent, both rules use the same emergency forecast, so gain is zero. With binary loss indicators the resulting gain is

$$(1-z_i)[g+(m-g)z_j].$$

When j is protected or never eligible, set its loss indicator to zero. This expression has a single-release effect on each input and a two-release interaction. In general the pairs are not consecutive, so we maximize exactly by retaining the last three loss indicators with the budget, at most eight states per count. A second program traverses the graph in reverse. Direct replays recompute the rule on the indicated losses. These identities hold for the specified fixed rule. They do not cover arbitrary retraining, adaptive dispatch or unobserved outages.

## Feedback and missing verification

The selection program uses an expanding validation period ending 21 decision days before each test quarter. Each included peak must have completed its settlement day and its publication guard. We cut future verification and publications physically in a separate test. Shocks during evaluation do not rewrite subsequent validation history. The experiment asks which fixed choice is made on earlier archive evidence. It is not a recursive simulation of learning from outage-corrupted feedback. A quarter at 1% permits zero missing releases after flooring.

For unverified targets, the absolute-loss difference on a pair is bounded by the separation of their predictions. We sum the worst reachable separations for conservative all-schedule bounds under stress. For a fixed schedule and mask, one unknown value y applies to every use of that target. The combined difference is piecewise linear in y and constant above the largest forecast. Evaluation at the forecast knots and a lower endpoint therefore gives the exact continuous range, also attained here for integer peaks. The separate certificates use zero or the largest observed half-hour as that endpoint. Partial days never enter the measured score.

[Design](DESIGN.md) · [After the primary analysis](FOLLOWUP.md) · [After pooled diagnostics](TIME.md) · [Rights](RIGHTS.md)
