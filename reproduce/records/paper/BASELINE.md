# When can a simpler deletion check do the job?

This is an implementation check of a mathematical identity. The main results for all loss budgets, agreements after any one deletion and the illustrative sparse entry were already known. No forecast, test set, loss, budget or decision changes here. Do not interpret this check as independent confirmation of the study.

**Question.** Could a user reproduce a threshold by deleting evaluation cases? Compare grouped case deletion with suppressing a release in a service. Use a whole issue date as the unit for the deletion calculation, which gives it the correct grouping. Use the same ordinary paired forecasts as the two replacement rules, the same verified uses, fixed protected comparison and the same failure budget. Retain every full-calendar panel, individual year and leave-one-year-out split, both lead schedules. No fitted shortage rate or grid search.

For each date `i` let `g_i` be its total saving across verified leads and `m_i` their count. Let `G` and `N` be the corresponding totals. Delete the uses assigned to dates `S`. Their removal gives a retained-sample mean

```text
(G - sum(g_i for i in S)) / (N - sum(m_i for i in S)).
```

That mean is undefined when no scores remain. If the missed forecast instead becomes available tomorrow, every affected use is still due but reverts to the protected prediction. Each use belongs to one date and no other prediction changes. The numerator is identical. The denominator is `N`. For a nonempty remainder the signs coincide on every named set. The first count erasing strict improvement also coincides when attained with a nonempty remainder. At fixed budget, sorting positive batch gains maximizes removed total gain. That need not minimize a mean **with changing denominator**. We make no such claim.

This check compares a direct implementation of grouped deletion with the released study. Compute daily gains and counts again from the public demand series, using the clock rule, and compare every cumulative numerator with the temporary-loss curve. Check every permanent-loss singleton against its date total. Record the first nonpositive budget for all three calculations and the number of scores left in the deletion witness. Retain zero and missing crossings. No report with unverified uses vanishes from the roster. This calculation does not cover the gappy transition, different comparison service, other reserves, insurance or different lead sets.

This relation builds on [case removal under additive metrics](https://doi.org/10.3390/a19080676). We implement the elementary grouped numerator ourselves. We do not ascribe these forecast assumptions to that paper. [Evaluating a specified latency](https://weatherbench-x.readthedocs.io/en/latest/how_to/forecast_latency.html) and replaying alternative histories are compatible. The extra question is whether a reduced record still determines the result when missing today's report changes a later prediction. For that question, one date's ordinary saving can be insufficient even if all the single removals have been tested.

Run `python -IBS deletion.py` in the unzipped paper kit or point it to a directory containing the pinned `inputs.zip` and `tables.zip` with `--records DIR`. The calculation uses Python 3.11 and no external packages.

Contains BMRS data © Elexon Limited copyright and database right 2026. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Preserve the credit, link and onward requirement in copies and adaptations.
