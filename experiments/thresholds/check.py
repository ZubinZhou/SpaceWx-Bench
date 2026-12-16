"""Check the offline study against integer source tables with only the standard library."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import argparse
import csv
import hashlib
import json

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent/'linked'/'results'


def rows(name):
    with (SOURCE/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def interval(scores, den):
    # Sweep the exact positive breakpoints. Equality must FAIL a strict decision.
    pivots = sorted(set([0]+[k for k in scores if k > 0]))
    length = [Fraction() for _ in scores]
    errors = [0 for _ in scores]
    for a, b in zip(pivots, pivots[1:]+[pivots[-1]+den]):
        state = [int(n > a) for n in scores]
        assert state == [int(n*2 > (a+b)) for n in scores]
        for j, status in enumerate(state):
            if state[0] != status:
                assert errors[j] in (0, status-state[0])
                errors[j] = status-state[0]
                length[j] += Fraction(b-a, den)
    for n, gap, flag in zip(scores, length, errors):
        assert flag*gap == Fraction(max(0, n)-max(0, scores[0]), den)
    return errors, length


def check(page):
    full = page.read_text(encoding='utf8')
    a, b = (HERE/'template.html').read_text(encoding='utf8').split('@@DATA@@')
    assert full.startswith(a) and full.endswith(b)
    raw = full[len(a):-len(b)]
    assert '<' not in raw
    data = json.loads(raw)
    table = rows('frontier')+[r for r in rows('minima') if r['task'] == 'D6']
    points = {('.'.join(list(r.values())[:6]), int(r['k'])): r for r in table}
    assert len(points) == len(table) == 4824 and len(data['tasks']) == 152
    masks = json.loads((SOURCE/'masks.json').read_bytes())
    counter, groups = Counter(), Counter()
    maxgap = {}
    examples = []
    for name, (d, points_out) in data['tasks'].items():
        task, year, scope, policy, ref, w = name.split('.')
        ids = data['ids']['.'.join([task, year, scope])]
        assert len(ids) == len(set(ids))
        kp = task == 'Kp'
        typ = (task, policy, ref)
        caps = list(range(len(ids)//10+1)) if kp else [len(ids)*p//100 for p in (0, 1, 5, 10, 25, 100)]
        assert [r[0] for r in points_out] == caps
        prior = None
        for j, record in enumerate(points_out):
            k = record[0]
            r = points.pop((name, k))
            assert d == r['denominator'] and len(ids) == int(r['reports'])
            assert list(record[1:4]) == [r[s] for s in ('separate', 'additive', 'exact')]
            if kp:
                assert record[13:] == [r['pair'], r['triple']]
            else:
                assert sorted(ids[n] for n in record[4]) == sorted(masks[name+'.'+r['pct']])
            assert len(record[4]) <= k and len(set(record[4])) == len(record[4])
            assert all(0 <= m < len(ids) for m in record[4])
            score = int(r['exact'])
            assert int(r['separate']) <= score and (prior is None or prior >= score)
            prior = score
            for m in (5, 7):
                lower = max(int(z[m]) for z in points_out[j:])
                upper = min(int(z[m+1]) for z in points_out[:j+1])
                assert lower <= score <= upper
                assert (lower, upper) == tuple(map(int, record[m+4:m+6]))
                assert int(record[5]) <= int(record[7]) <= int(record[8]) <= int(record[6])
            interior = 0 < k < len(ids)
            groups[typ] += 1
            counter[typ, 'interior'] += int(interior)
            for m in (5, 7, 9, 11):
                counter[typ, m] += int(interior and max(0, int(record[m])) == max(0, int(record[m+1])))
            names = ['exact', 'separate', 'additive']+(['pair', 'triple'] if kp else [])
            errors, gaps = interval([int(r[t]) for t in names], int(d))
            for method, side, width in zip(names, errors, gaps):
                counter[typ, method, side] += 1
                maxgap[typ, method] = max(width, maxgap.get((typ, method), Fraction(0)))
                if side and method == 'triple':
                    examples.append((name, k, score/int(d), int(r[method])/int(d)))
    assert not points
    assert [(name, k) for name, k, _, _ in examples] == [
        ('Kp.2025.wmo.chain.matched.31', k) for k in (11, 12)]
    for item in examples:
        print('Third-order change', *item)
    for typ in sorted(groups):
        print(*typ, groups[typ], 'budget points')
        for m in (['separate', 'additive', 'pair', 'triple'] if typ[0] == 'Kp' else ['separate', 'additive']):
            print(m, 'false reject', counter[typ, m, -1], 'false pass', counter[typ, m, 1],
                  'max interval %.7f' % float(maxgap[typ, m]))
        print('All thresholds resolved (interior)', [counter[typ, m] for m in (5, 7, 9, 11)],
              'of', counter[typ, 'interior'])
    key = ('Kp', 'chain', 'matched')
    assert [counter[key, t, 1] for t in ('additive', 'pair', 'triple')] == [610, 104, 2]
    assert counter[key, 'separate', -1] == 132
    active = [t for t in groups if t[1] in ('chain', 'never')]
    total = [sum(counter[t, m] for t in active) for m in ('interior', 5, 7, 9, 11)]
    assert total == [2296, 1973, 2067, 1973, 2067]
    print('Interacting panels', total)
    print('Verified', len(table), 'points in', hashlib.sha256(page.read_bytes()).hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Please enable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('html', type=Path, nargs='?', default=HERE.parents[1]/'paper/Outages.html')
    check(parser.parse_args().html)
