"""Statistical checks for identical information routing and entry-opportunity diagnostics."""
from collections import defaultdict
import sys
from pathlib import Path
import numpy as np
from feeds import need, rows, table
from paired import bands, fmt, draws, SPAN, STORM_SEED
from state import COLUMNS, SERVICES, EVENTS, PERIODS, GROUPS, warnings

STATES = ['quiet', 'recovered', 'last_active']
ROUTES = [('S', 'L'), ('L', 'H'), ('S', 'H')]
RULE = [('W', 'Q'), ('Q', 'S'), ('Q', 'H')]


def compute(data, out):
    source = list(rows(data/'blocks.csv'))
    columns = list(source[0])[4:]
    by = {k: i for i, k in enumerate(columns)}
    raw = np.full((2, 4, 14, 3, 3, len(columns)), np.nan)
    for v in source:
        y = int(v['year'])
        p = int(y >= 2022)
        pos = (p, y-int(PERIODS[p][:4]), int(v['block']), EVENTS.index(v['event']), int(v['state']))
        need(np.isnan(raw[pos]).all(), 'duplicate')
        raw[pos] = [float(v[c] or 0) for c in columns]
    need(np.all(np.isfinite(raw) & (raw >= 0)) and np.all(raw[..., 2] <= 24*raw[..., 0]), 'blocks')
    scores, parts, contrasts, desc = [], [], [], []
    samples = defaultdict(list)
    for ix, period in enumerate(PERIODS):
        full = raw[ix].sum((0, 1))
        for i, name in enumerate(EVENTS):
            n = full[i, :, 0].sum()
            for g, group in enumerate(STATES):
                a = full[i, g]
                row = dict(period=period, event=name, state=group, n=int(a[0]), positives=int(a[1]),
                           rate=fmt(a[1]/a[0]), hours=fmt(a[2]/a[0]) if i != 1 else '')
                row.update({k: fmt(1000*a[by[k]]/a[0]) if i != 1 or not k.endswith('_Q') else ''
                            for k in columns[3:]})
                scores.append(row)
                for m in ('TCN', 'tree'):
                    pairs = [('W', 'H'), ('W', 'S')]+(ROUTES if m == 'TCN' else [('S', 'H')])
                    if name != 'presence':
                        pairs += RULE
                    for v, w in pairs:
                        left, right = by[m+'_'+v], by[m+'_'+w]
                        parts.append(dict(period=period, event=name, state=group, learner=m, base=v,
                            candidate=w, n=int(a[0]), total=int(n), gain=fmt(1000*(a[left]-a[right])/a[0]),
                            contribution=fmt(1000*(a[left]-a[right])/n)))
        blocks = raw[ix]
        combined = np.stack([blocks.sum(3), blocks[:, :, :, 0], blocks[:, :, :, 1:].sum(3)], axis=3)
        totals = combined.sum((0, 1))
        boot = {}
        for span in SPAN:
            sums = sum(np.einsum('bd,dijk->bijk', draws(int(period[:4])+yr, 14, span, STORM_SEED),
                                 combined[yr], optimize=False) for yr in range(4))
            boot[span] = sums*1000/sums[..., :1]
        for g, group in enumerate(GROUPS):
            for i, event in enumerate(EVENTS):
                choices = [('route', m, ROUTES) for m in SERVICES if m != 'tree']
                if event != 'presence' and not g:
                    choices += [('hours', m, RULE) for m in ['TCN', 'tree']]
                for question, m, pairs in choices:
                    for a, b in pairs:
                        left, right = by[m+'_'+a], by[m+'_'+b]
                        s = totals[i, g]
                        row = dict(question=question, period=period, event=event, state=group,
                            learner=m, base=a, candidate=b, n=int(s[0]), positives=int(s[1]),
                            gain=fmt(1000*(s[left]-s[right])/s[0]))
                        if m in ('TCN', 'tree'):
                            for span, z in boot.items():
                                v = z[:, i, g, left]-z[:, i, g, right]
                                family = question+'-'+m+('-conditional' if g else '-marginal')
                                samples[family, span].append((len(contrasts), v))
                        contrasts.append(row)
    bands(COLUMNS, samples, contrasts, desc)
    need(sorted(t['size'] for t in desc) == [12]*4+[18]*2+[36]*2, 'family')
    table(out/'route_parts.csv', parts)
    table(out/'route_bands.csv', contrasts)
    table(out/'route_scores.csv', scores)
    table(out/'route_families.csv', desc)
    warnings(data, out, prefix='route_', count=36)
    print('Route and opportunity controls', len(contrasts), 'rows, families', len(desc))


if __name__ == '__main__':
    compute(*map(Path, sys.argv[1:]))
