"""Audit batched bounds and every integer Kp budget up to ten percent."""
from pathlib import Path
import sys
from collections import Counter
from itertools import product
from grid import problems, measures, KP_WEIGHTS, RADIO_WEIGHTS, K_RATES, R_RATES, DIMS
from shared import need, solve, combine, Problem
from feeds import table, rows, save
from certify import decide


def panels(folder, out, nonlinear=None):
    for key, parts, counts, raw in problems(folder, out):
        is_kp = key[0] == 'Kp'
        if nonlinear is not None and nonlinear != (key[3] in ['chain', 'never']):
            continue
        for q in (KP_WEIGHTS if is_kp else RADIO_WEIGHTS):
            a, den = measures(key[0], counts, q)
            p = combine(parts, a)
            yield key+(''.join(map(str, q)),), p, den, parts, a


def queries(p, den, kp, include_endpoints=False):
    rates = K_RATES if kp else R_RATES
    return [(pct*p.n//100, c*den//100, pct, c)
            for pct in rates if include_endpoints or pct not in (0, 100)
            for c in ((0, 25, 50) if kp else (0, 10, 50))]


def run(out):
    data = out/'data'
    cert, frontier, first = [], [], []
    witnesses = {}
    keys = (*DIMS, 'weights')
    gold = {tuple(x[k] for k in keys)+(int(x['k']),): int(x['exact'])
            for x in rows(out/'minima.csv')}
    for id_, p, den, parts, a in panels(data, out):
        is_kp = id_[0] == 'Kp'
        head = dict(zip(keys, id_))
        grid = queries(p, den, is_kp, include_endpoints=True)
        batch = decide(p, [(k, h) for k, h, _, _ in grid])
        for k, h, pct, c in grid:
            ans = batch[k, h]
            exact = gold[id_+(k,)]
            need(ans.low <= exact <= ans.high and ans.accepted == (exact > h), 'batch decision')
            need(p.value(ans.lost) == ans.high and len(ans.lost) <= k, 'certificate witness')
            cert.append(dict(**head, pct=pct, k=k, cost=f'{c/100:.2f}', stage=ans.stage,
                pass_test=int(ans.accepted), low=ans.low, high=ans.high, exact=exact,
                denominator=den, n_lost=len(ans.lost)))
        if not is_kp:
            continue
        budgets = range(p.n//10+1)
        exact = solve(p, budgets, True)
        ind = [solve(q, budgets, False) for q in parts]
        trunc = [solve(Problem(p.reports, p.gain, {s: val for s, val in p.terms.items() if len(s) <= degree}),
                       budgets, False) for degree in (2, 3)]
        thresholds = [(k, c*den//100) for k in budgets for c in (0, 25, 50)]
        calls = decide(p, thresholds, exact=False)
        scores = []
        for k in budgets:
            v = dict(separate=sum(w*z[k][0] for w, z in zip(a, ind)),
                     additive=p.approximation(k)[0], pair=trunc[0][k][0],
                     triple=trunc[1][k][0], exact=exact[k][0])
            scores.append(v)
            stages = {}
            for c in (0, 25, 50):
                h = c*den//100
                ans = calls.get((k, h))
                if ans:
                    need(ans.low <= v['exact'] <= ans.high and (v['exact'] > h) == ans.accepted
                         and p.value(ans.lost) == ans.high and len(ans.lost) <= k, 'integer frontier')
                stages['stage_%d' % c] = ans.stage if ans else 'exact'
                for name in ('separate', 'additive', 'exact'):
                    need(abs(v[name]/den-c/100) > 1.e-7, 'ambiguous rounding')
            frontier.append(dict(**head, reports=p.n, k=k, **v, denominator=den, **stages))
        for c in (0, 25, 50):
            def stop(name):
                seq = [x[name] for x in scores]
                need(all(i >= j for i, j in zip(seq, seq[1:])), 'frontier monotonicity')
                return next((k for k, val in enumerate(seq) if val*100 <= c*den), '')
            summary = dict(**head, cost=f'{c/100:.2f}', reports=p.n, max_k=p.n//10)
            for method in scores[0]:
                summary[method] = stop(method)
            first.append(summary)
            endpoint = summary['exact']
            index = '.'.join((*id_, str(c)))
            if endpoint != '':
                value, mask = exact[endpoint]
                need(100*value <= c*den and (not endpoint or 100*exact[endpoint-1][0] > c*den)
                     and len(mask) == endpoint and p.value(mask) == value, 'least failure')
                witnesses[index] = [p.reports[k] for k in mask]
            else:
                witnesses[index] = None
    need(len(cert) == 2304 and len(first) == 216, 'surface')
    save(out/'failure_masks.json', witnesses)
    table(out/'screen.csv', cert)
    table(out/'frontier.csv', frontier)
    table(out/'first_failure.csv', first)
    print('Checked', len(cert), 'grid calls and', len(frontier)*3, 'integer budget calls.')
    print(Counter((t['policy'], t['stage']) for t in cert if t['pct'] not in (0, 100)))


if __name__ == '__main__':
    run(Path(sys.argv[1]))
