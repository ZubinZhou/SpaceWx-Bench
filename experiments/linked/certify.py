"""Batch strict decisions. Cache bounds for all budgets with the same active orders."""
from collections import defaultdict
from dataclasses import dataclass
from itertools import accumulate
from shared import need, charges, best, solve


@dataclass(frozen=True)
class Decision:
    accepted: bool
    stage: str
    low: int
    high: int
    lost: tuple


def prefixes(p, load, budget, scale=1):
    """One sort. A signed term is triggered at the largest rank of any member."""
    order = best_all(load, budget)
    rank = [budget+1]*p.n
    for i, key in enumerate(order, 1):
        rank[key] = i
    events = [0]*(budget+1)
    for term, cost in p.terms.items():
        r = rank[term[0]]
        for member in term[1:]:
            if rank[member] > r:
                r = rank[member]
        if r <= budget:
            events[r] += cost
    damage = list(accumulate(events))
    highest = [(0, 0)]
    for i, val in enumerate(damage[1:], 1):
        highest.append((val, i) if val > highest[-1][0] else highest[-1])
    upper = list(accumulate((max(0, load[i]) for i in order), initial=0))
    def read(k):
        c, j = highest[k]
        return p.gain-upper[k]//scale, p.gain-c, tuple(sorted(order[:j]))
    return read


def best_all(load, budget):
    # Include nonpositive ranks only for feasible replay, never for an upper charge.
    return sorted(range(len(load)), key=load.__getitem__, reverse=True)[:budget]


def decide(p, queries, refine=True, trace=True, exact=True):
    """queries = (k, integer floor of the threshold in the problem's units).

    Every answer is certified or solved. When exact=False an unresolved key
    is missing. A returned high endpoint has a witness if trace=True.
    """
    pending = sorted(set(queries))
    need(pending and all(type(k) is int and 0 <= k <= p.n and type(h) is int
                         for k, h in pending), 'integer cap/threshold')
    result = {}
    order = max(map(len, p.terms), default=0)
    if order <= 1:
        answers = solve(p, [k for k, h in pending], trace)
        for k, h in pending:
            x, mask = answers[k]
            result[k, h] = Decision(x > h, 'linear', x, x, mask)
        return result
    singles = prefixes(p, p.singles(), pending[-1][0])
    by_order = defaultdict(list)
    for k, h in pending:
        if k < 2:
            value, high, mask = singles(k)
            need(value == high, 'singleton')
            result[k, h] = Decision(value > h, 'linear', value, value, mask if trace else ())
        else:
            by_order[min(k, order)].append((k, h))
    unresolved = []
    for degree, group in by_order.items():
        cap = group[-1][0]
        witness = {k: singles(k)[1:] for k in set(k for k, _ in group)}
        lower = {}
        for phase in ('uniform', 'balanced') if refine else ('uniform',):
            if not group:
                break
            loads, scale = charges(p, degree, phase == 'balanced')
            ranked = prefixes(p, loads, cap, scale)
            next_group = []
            for k in set(i for i, _ in group):
                lo, hi, mask = ranked(k)
                lower[k] = max(lo, lower.get(k, lo))
                witness[k] = min(witness[k], (hi, mask))
                need(lower[k] <= witness[k][0], 'invalid bound')
            for k, h in group:
                lo = lower[k]
                hi, mask = witness[k]
                if lo > h or hi <= h:
                    result[k, h] = Decision(lo > h, phase, lo, hi, mask if trace else ())
                else:
                    next_group.append((k, h))
            group = next_group
        unresolved.extend(group)
    if exact and unresolved:
        values = solve(p, [k for k, h in unresolved], trace)
        for k, h in unresolved:
            v, mask = values[k]
            result[k, h] = Decision(v > h, 'exact', v, v, mask)
    return result
