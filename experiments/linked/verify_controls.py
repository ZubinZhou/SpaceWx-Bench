"""Relate every refined state cell to the original blocks. Recompute routing and timing."""
from pathlib import Path
from collections import defaultdict
import sys
import numpy as np
from verify_state import read, verify_seals, alarm_checks
from verify_bands import draw_indices, resample, validate


def audit(src, folder, out):
    verify_seals(folder, extra=True)
    alarm_checks(folder, out, 'route_')
    base = read(src/'blocks.csv')
    roster = read(folder/'blocks.csv')
    key = lambda x: (x['year'], x['block'], x['event'])
    cells = {(*key(x), x['state']): x for x in roster}
    assert len(cells) == 1008 and len(base) == 672
    for row in base:
        subset = [cells[(*key(row), level)] for level in ('0' if row['recent'] == '0' else '12')]
        for k in list(row)[4:]:
            assert abs(sum(float(item[k]) for item in subset)-float(row[k])) < 1e-10
    for row in roster:
        if row['event'] == 'presence':
            assert row['possible_hours'] == row['tree_Q'] == row['TCN_Q'] == ''
            continue
        allowed = int(row['possible_hours'])
        expected = 1 if row['event'] == 'entry' else 7
        if row['state'] == '0':
            assert allowed == 24*int(row['n']) and all(row[k+'_W'] == row[k+'_Q'] for k in ['TCN','tree'])
        elif row['state'] == '2':
            assert allowed == expected*int(row['n'])
        else:
            assert (expected+1)*int(row['n']) <= allowed <= 24*int(row['n'])
    bands, cache = defaultdict(list), {}
    fields = list(roster[0])[4:]
    def aggregate(p, e, s, length):
        id_ = p, e, s, length
        if id_ not in cache:
            start = int(p[:4])
            total = 0
            for y in range(start, start+4):
                a = np.zeros((14, len(fields)))
                for b in range(14):
                    for st in s:
                        r = cells[str(y), str(b), e, st]
                        a[b] += [float(r[k] or 0) for k in fields]
                if length:
                    total = total + resample(a, draw_indices(121693, y, 14, length), length)
                else:
                    total = total + a.sum(0)
            cache[id_] = total
        return cache[id_]
    states = dict(quiet='0', recovered='1', last_active='2', all='012', active='12')
    for t in read(out/'route_bands.csv'):
        m, q, s = t['learner'], t['question'], t['state']
        i, j = [fields.index(m+'_'+t[k]) for k in ('base', 'candidate')]
        for length in (28, 56):
            x = aggregate(t['period'], t['event'], states[s], length)
            v = 1000*(x[:, i]-x[:, j])/x[:, 0]
            assert abs(v[0]-float(t['gain'])) < 6e-9
            if m in ('tree', 'TCN'):
                f = q+'-'+m+('-marginal' if s == 'all' else '-conditional')
                bands[f, length].append((t, v))
    for t in read(out/'route_parts.csv'):
        m = t['learner']
        x = aggregate(t['period'], t['event'], states[t['state']], 0)
        size = aggregate(t['period'], t['event'], '012', 0)[0]
        left, right = [fields.index(m+'_'+t[k]) for k in ('base', 'candidate')]
        assert int(t['n']) == x[0] and int(t['total']) == size
        assert abs(1000*(x[left]-x[right])/size-float(t['contribution'])) < 6e-9
    for t in read(out/'route_scores.csv'):
        x = aggregate(t['period'], t['event'], states[t['state']], 0)
        assert x[0] == int(t['n']) and int(t['positives']) == x[1]
        if t['event'] != 'presence':
            assert abs(x[2]/x[0]-float(t['hours'])) < 6e-9
        for i, k in enumerate(fields[3:], 3):
            if t[k]:
                assert abs(x[i]*1000/x[0]-float(t[k])) < 6e-9
    print('All 1,008 state subdivisions replayed. Independent route/timing interval checks',
          validate(bands, read(out/'route_families.csv')))


if __name__ == '__main__':
    assert __debug__, 'run without -O'
    audit(*map(Path, sys.argv[1:]))
