"""Prepare the offline decisions and witnesses from a complete linked replay."""
import csv
import hashlib
import itertools
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LINK = HERE.parent/'linked'
sys.path.insert(0, str(LINK))
import numpy as np
from boundary import panels
from certify import prefixes
from shared import charges, solve, Problem
from verify_outages import rebuild, local_costs, actual, solar
from feeds import rows


def need(ok, why):
    if not ok:
        raise ValueError(why)


def envelope(intervals):
    """Return the pointwise tight interval given only monotonicity and the supplied bounds."""
    low = list(itertools.accumulate((a for a, b in reversed(intervals)), max))[::-1]
    high = list(itertools.accumulate((b for a, b in intervals), min))
    need(all(a <= b for a, b in zip(low, high)), 'contradictory bounds')
    return list(zip(low, high))


def bounds(p, budgets):
    degree = max(map(len, p.terms), default=0)
    limit = budgets[-1]
    single = prefixes(p, p.singles(), limit)
    lookup = {}
    uniform, refined = [], []
    for k in budgets:
        lo, hi, _ = single(k)
        d = min(degree, k)
        if d <= 1:
            need(lo == hi, 'linear')
            uniform.append((lo, hi))
            refined.append((lo, hi))
        else:
            if d not in lookup:
                lookup[d] = []
                for balance in (False, True):
                    weight, scale = charges(p, d, balance)
                    lookup[d].append(prefixes(p, weight, limit, scale))
            l1, u1, _ = lookup[d][0](k)
            l2, u2, _ = lookup[d][1](k)
            uniform.append((l1, min(hi, u1)))
            refined.append((max(l1, l2), min(hi, u1, u2)))
    return uniform, refined, envelope(uniform), envelope(refined)


def scenarios(out):
    for name in ('frontier.csv', 'minima.csv', 'masks.json'):
        need((out/name).read_bytes() == (LINK/'results'/name).read_bytes(), 'input bytes')
    kp = list(rows(out/'frontier.csv'))
    d6 = [v for v in rows(out/'minima.csv') if v['task'] == 'D6']
    table = {tuple(list(r.values())[:6])+(int(r['k']),): r for r in kp+d6}
    need(len(table) == 4824, 'budget points')
    sets = json.loads((out/'masks.json').read_bytes())
    dtab = {'.'.join(list(r.values())[:7]): r for r in d6}
    need(solar(out/'data', dtab, {k: v for k, v in sets.items() if k.startswith('D6.')}) == 480,
         'D6 dates')
    tasks, files = {}, {}
    raw, clocks = rebuild(out/'data')
    largest = 0.
    for key, p, den, parts, mult in panels(out/'data', out):
        task, period, scope, policy, ref, weights = key
        name = '.'.join(key)
        ids = '.'.join(key[:3])
        need(files.setdefault(ids, list(p.reports)) == list(p.reports), 'budget universe')
        is_kp = task == 'Kp'
        if is_kp:
            caps = list(range(p.n//10+1))
            exact = solve(p, caps, True)
            book = clocks[period, scope]
            need(list(p.reports) == sorted(book, key=lambda x: (book[x], x)), 'report order')
            ix = {x: i for i, x in enumerate(p.reports)}
            uses = [local_costs(raw[period, scope, h], ix, policy == 'chain',
                                int(ref == 'constant'))[-1] for h in (24, 48)]
        else:
            caps = [p.n*r//100 for r in (0, 1, 5, 10, 25, 100)]
            ix = {x: i for i, x in enumerate(p.reports)}
        series = []
        all_bounds = bounds(p, caps)
        for i, k in enumerate(caps):
            r = table.pop(key+(k,))
            n = int(r['exact'])
            need(den == int(r['denominator']) and p.n == int(r['reports']), 'identity')
            if is_kp:
                v, witness = exact[k]
                need(v == n, 'optimum')
                lost = set(witness)
                raw_value = sum(int(w)*actual(opts, lost) for w, opts in zip(weights, uses))/sum(map(int, weights))
                largest = max(largest, abs(raw_value-n/den))
            else:
                witness = [ix[t] for t in sets[name+'.'+str(r['pct'])]]
            need(p.value(witness) == n and len(set(witness)) == len(witness) <= k, 'replay')
            item = [k, *[r[x] for x in ['separate', 'additive', 'exact']], sorted(witness)]
            for j, band in enumerate(all_bounds):
                lo, hi = band[i]
                need(lo <= n <= hi, 'bound')
                item.extend([str(lo), str(hi)])
            if is_kp:
                item.extend([r['pair'], r['triple']])
            series.append(item)
        tasks[name] = [str(den), series]
    need(len(tasks) == 152 and not table and largest < 1e-7, 'coverage')
    print('Verified', len(tasks), 'panels, 4344 Kp and 480 D6 witnesses. Max Kp discrepancy', largest)
    return {'ids': files, 'tasks': tasks}


def example():
    # Exhaustive sharpness test of the monotone envelope on all small integer boxes.
    grid = range(-1, 3)
    boxes = [(a, b) for a in grid for b in grid if a <= b]
    sequences = [p for p in itertools.product(grid, repeat=3) if p[0] >= p[1] >= p[2]]
    for cells in itertools.product(boxes, repeat=3):
        possible = [p for p in sequences if all(a <= x <= b for x, (a, b) in zip(p, cells))]
        if not possible:
            try:
                envelope(cells)
            except ValueError:
                continue
            raise ValueError('infeasible')
        for i, (a, b) in enumerate(envelope(cells)):
            need(set(p[i] for p in possible) == set(range(a, b+1)), 'sharpness')
    print('Verified 1000 small interval systems.')


if __name__ == '__main__':
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit('python -B build.py LINKED_OUTPUT NEW_FILE.html')
    example()
    data = scenarios(Path(sys.argv[1]).resolve())
    encoded = json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False)
    need('<' not in encoded, 'unsafe data')
    template = (HERE/'template.html').read_text(encoding='utf8')
    need(template.count('@@DATA@@') == 1, 'template')
    payload = template.replace('@@DATA@@', encoded).encode('utf8')
    Path(sys.argv[2]).open('xb').write(payload)
    print('Offline file', len(payload), hashlib.sha256(payload).hexdigest())
