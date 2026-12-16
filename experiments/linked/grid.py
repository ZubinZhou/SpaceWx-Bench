"""Replay the complete outage design. All optimizers see the same availability."""
from pathlib import Path
from itertools import product
from collections import defaultdict, Counter
from math import prod
import sys

from feeds import (HERE, CLOCKS, PANELS, SCALE, kp, solar, ledger, radio_inputs,
                   rows, table, save, load)
from shared import need, Problem, combine, solve, screen

RADIO_WEIGHTS = ((1, 1, 1), (3, 1, 1), (1, 3, 1), (1, 1, 3))
KP_WEIGHTS = ((1, 1), (3, 1), (1, 3))
K_RATES = (0, 1, 5, 10)
R_RATES = (0, 1, 5, 10, 25, 100)
DIMS = ('task', 'period', 'scope', 'policy', 'reference')


def problems(folder, out):
    data = ledger(folder, out)
    for year, clock in product(PANELS, CLOCKS):
        groups = [data[year, clock, h] for h in (24, 48)]
        for policy, ref in product(('direct', 'chain'), ('matched', 'constant')):
            parts, counts = kp(groups, policy, ref)
            key = 'Kp', year, clock, policy, ref
            yield key, parts, counts, groups
    for panel, feed in radio_inputs(folder).items():
        for scope, recovery in product(('triples', 'calendar'), ('next', 'never')):
            parts, counts = solar(feed, scope, recovery)
            yield ('D6', panel, scope, recovery, 'persistence'), parts, counts, feed


def measures(task, counts, q):
    if task == 'D6':
        return q, 2*sum(v*n for v, n in zip(q, counts))
    # Horizon means, then a weighted average. Scale exactly to Brier x 1000.
    mult = tuple(v*(prod(counts)//n) for v, n in zip(q, counts))
    return mult, (SCALE//1000)*sum(q)*prod(counts)


def status(yes, estimated):
    if yes == estimated:
        return 'pass' if yes else 'reject'
    return 'false_reject' if yes else 'false_pass'


def sign(v, c, den):
    return int(v)*100 > c*den


def certify(low, high, c, den):
    if sign(low, c, den):
        return 'pass'
    if not sign(high, c, den):
        return 'reject'
    return 'solve'


def evaluate(folder, out):
    reference = {(r['panel'], r['scope'], r['return'], r['weights'], int(r['pct'])): r
                 for r in rows(folder/'experiments/decisions/results/minima.csv')}
    audit = {}
    tests, masks, usage, levels = [], {}, [], []
    all_kp, old = 0, 0
    for key, parts, counts, raw in problems(folder, out):
        task, period, scope, policy, control = key
        labels = dict(zip(DIMS, key))
        is_kp = task == 'Kp'
        n = parts[0].n
        qset = KP_WEIGHTS if is_kp else RADIO_WEIGHTS
        rates = K_RATES if is_kp else R_RATES
        costs = (0, 25, 50) if is_kp else (0, 10, 50)
        budgets = [n*pct//100 for pct in rates]
        separate = [solve(p, budgets, trace=False) for p in parts]
        names = parts[0].reports
        if is_kp and control == 'matched' and policy == 'chain':
            hist = Counter(a for items in raw for i in items for a, _, _ in i['options'])
            for lead, items in zip((24, 48), raw):
                sizes = Counter(len(t['options']) for t in items)
                usage.append(dict(year=period, clock=scope, lead=lead, files=n,
                                  start=items[0]['issue'], end=items[-1]['issue'],
                                  n=len(items), covered=len(items)-sizes[0],
                                  backup=sum(v for k, v in sizes.items() if k >= 2),
                                  max_depth=max(sizes), max_uses=max(hist.values()),
                                  first=names[0], last=names[-1]))
        for q in qset:
            weight = ''.join(map(str, q))
            a, den = measures(task, counts, q)
            p = combine(parts, a)
            exact = solve(p, budgets)
            # Successive truncations are diagnostic, not lower or upper bounds.
            if is_kp and policy == 'chain':
                trunc = {order: solve(Problem(names, p.gain, {s: c for s, c in
                              p.terms.items() if len(s) <= order}), budgets, False)
                         for order in (2, 3)}
            for pct, k in zip(rates, budgets):
                value, witness = exact[k]
                approx, assumed = p.approximation(k)
                split = sum(w*r[k][0] for w, r in zip(a, separate))
                need(split <= value <= p.gain, 'independent bound')
                need(value == p.value(witness) and len(witness) <= k, 'mask')
                low, high, hi_mask, kind = screen(p, k)
                u, v, _, _ = screen(p, k, False)
                need(u <= low <= value <= high <= v and high == p.value(hi_mask)
                     and value <= p.value(assumed), 'two-sided bound')
                if policy in ('direct', 'next'):
                    need(not p.width and approx == value, 'linear control')
                if is_kp:
                    all_kp += 1
                    missing = {names[i] for i in witness}
                    fallback = sum(bool(x['options']) and x['options'][0][0] in missing
                                   and policy == 'chain' and
                                   any(t[0] not in missing for t in x['options'][1:])
                                   for group in raw for x in group)
                    for cost in costs:
                        for z in (value, split, approx):
                            need(abs(z/den-cost/100) > 1.e-7, 'rounding-sensitive decision')
                    if policy == 'chain':
                        levels.append(dict(**labels, weights=weight, pct=pct, k=k,
                            degree1=approx, degree2=trunc[2][k][0], degree3=trunc[3][k][0],
                            exact=value, denominator=den))
                else:
                    ref = reference[(period, scope, policy, weight, pct)]
                    need(all(int(ref[part]) == actual for part, actual in [
                        ('reports', n), ('k', k), ('nominal', p.gain), ('denominator2', den),
                        ('shared', value), ('independent', split), ('additive', approx)]),
                        'disagreement with D6')
                    old += 1
                    fallback = ''
                ident = '.'.join((*key, weight, str(pct)))
                masks[ident] = [names[t] for t in witness]
                row = dict(**labels, weights=weight, pct=pct, reports=n, k=k,
                           used=len(witness), older_uses=fallback,
                           width=p.width, order=max(map(len, p.terms), default=0),
                           nominal=p.gain, exact=value, separate=split, additive=approx,
                           additive_replay=p.value(assumed), low=low, high=high,
                           uniform_low=u, uniform_high=v, denominator=den, certificate=kind)
                audit[ident] = row
                for c in costs:
                    yes = sign(value, c, den)
                    verdict = certify(low, high, c, den)
                    if verdict != 'solve':
                        need((verdict == 'pass') == yes, 'screen error')
                    tests.append(dict(**labels, weights=weight, pct=pct, reports=n, k=k,
                         cost=f'{c/100:.2f}', nominal=f'{p.gain/den:.9f}',
                         exact=f'{value/den:.9f}', separate=f'{split/den:.9f}',
                         additive=f'{approx/den:.9f}', replay=f'{p.value(assumed)/den:.9f}',
                         margin=f'{value/den-c/100:.9f}',
                         independent_call=status(yes, sign(split, c, den)),
                         additive_call=status(yes, sign(approx, c, den)),
                         uniform=certify(u, v, c, den), refined=verdict))
        print('grid', *key, n, flush=True)
    need(old == len(reference) == 480 and all_kp == 288, 'complete grids')
    table(out/'decisions.csv', tests)
    table(out/'minima.csv', audit.values())
    table(out/'orders.csv', levels)
    table(out/'coverage.csv', usage)
    save(out/'masks.json', masks)


if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    evaluate(out/'data', out)
