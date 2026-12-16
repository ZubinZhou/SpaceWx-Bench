"""Post hoc protection against comparing significance across D2 learner families.

One family across all 112 marginal tests. Also test (S to L) minus (L to H)
directly. This does not turn a post-selection analysis into a blind test.
"""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np
from feeds import rows, table, need
from paired import draws, fmt, STORM_SEED, bands
from verify_bands import validate, draw_indices, resample


def expressions(m, event):
    pairs = ['WS', 'WB', 'WH', 'BH', 'SH']
    if m == 'TCN':
        pairs += ['WL', 'SL', 'LH']
    if event != 'presence':
        pairs.extend(['WQ', 'QS', 'QH'])
        if m == 'TCN':
            pairs.append('QL')
    for a, b in pairs:
        yield a+b, {a: 1, b: -1}
    if m == 'TCN':
        yield 'SL-LH', {'S': 1, 'L': -2, 'H': 1}


def pool(data, out):
    raw = list(rows(data/'blocks.csv'))
    columns = list(raw[0])[4:]
    index = {name: i for i, name in enumerate(columns)}
    items, diagnostic = [], []
    family = defaultdict(list)
    for start in (1993, 2022):
        p = f'{start}-{str(start+3)[-2:]}'
        for e in ('entry', 'presence', 'ahead'):
            blocks = np.zeros((4, 14, len(columns)))
            for r in raw:
                yr = int(r['year'])-start
                if 0 <= yr < 4 and r['event'] == e:
                    blocks[yr, int(r['block'])] += [float(r[x] or 0) for x in columns]
            y = blocks.sum(1)
            b = y.sum(0)
            point = np.concatenate([b[None], b-y])
            stats = {0: point}
            for span in (28, 56):
                stats[span] = sum(np.einsum('ij,jk->ik', draws(start+j, 14, span, STORM_SEED),
                                            blocks[j]) for j in range(4))
            for model in ('TCN', 'tree'):
                for label, c in expressions(model, e):
                    def values(x):
                        return 1000*sum(v*x[:, index[model+'_'+k]] for k, v in c.items())/x[:, 0]
                    dx = values(point)
                    row = dict(period=p, event=e, learner=model, comparison=label, gain=fmt(dx[0]),
                               delete_min=fmt(dx[1:].min()), delete_max=fmt(dx[1:].max()))
                    for span in (28, 56):
                        family['all-marginal', span].append((len(items), values(stats[span])))
                    items.append(row)
    need(len(items) == 112, 'multiplicity')
    bands([], family, items, diagnostic)
    table(out/'pooled_bands.csv', items)
    table(out/'pooled_family.csv', diagnostic)


def independent(data, out):
    source = list(rows(data/'blocks.csv'))
    rows_in = list(rows(out/'pooled_bands.csv'))
    checked = defaultdict(list)
    for row in rows_in:
        start = int(row['period'][:4])
        label = row['comparison']
        series = label.split('-')
        arr = np.zeros((4, 14, 2))
        for r in source:
            year = int(r['year'])-start
            if r['event'] != row['event'] or year not in range(4):
                continue
            score = lambda letter: float(r[row['learner']+'_'+letter])
            change = sum((1-2*i)*(score(a)-score(b)) for i, (a, b) in enumerate(series))
            arr[year, int(r['block'])] += (int(r['n']), change)
        for span in (28, 56):
            res = sum(resample(x, draw_indices(121693, start+i, 14, span), span)
                      for i, x in enumerate(arr))
            checked['all-marginal', span].append((row, 1000*res[:, 1]/res[:, 0]))
        remove = [np.delete(arr, t, axis=0).sum((0, 1)) for t in range(4)]
        vals = [d/n*1000 for n, d in remove]
        need(abs(min(vals)-float(row['delete_min'])) < 6e-9 and
             abs(max(vals)-float(row['delete_max'])) < 6e-9, 'deletion')
    print('Pooled sensitivity checked', validate(checked, rows(out/'pooled_family.csv')))


if __name__ == '__main__':
    assert __debug__
    data, out = map(Path, sys.argv[1:])
    pool(data, out)
    independent(data, out)
