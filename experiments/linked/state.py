"""Recreate Dst state, history and unique-onset comparisons from sufficient statistics."""
import sys
from pathlib import Path
from collections import defaultdict
import numpy as np
from feeds import table, rows, need
from paired import draws, fmt, bands, STORM_SEED, SPAN

SERVICES = ['TCN', 'tree', 's11', 's37', 's71']
PRIMARY = [('W', 'S'), ('S', 'H'), ('W', 'B'), ('B', 'H')]
EVENTS = ['entry', 'presence', 'ahead']
GROUPS = ['all', 'quiet', 'active']
PERIODS = ['1993-96', '2022-25']
LABELS = ['n', 'positive', 'P']+[k+'_'+v for k in SERVICES for v in 'WSBH']
INDEX = {f: j for j, f in enumerate(LABELS)}
COLUMNS = ['lo28', 'hi28', 'lo56', 'hi56']


def load_counts(data):
    a = np.full((2, 4, 14, 3, 2, len(LABELS)), np.nan)
    for t in rows(data/'blocks.csv'):
        y = int(t['year'])
        j = int(y >= 2022)
        i = y-(2022 if j else 1993)
        ix = (j, i, int(t['block']), EVENTS.index(t['event']), int(t['recent']))
        need(np.isnan(a[ix]).all(), 'duplicate state block')
        a[ix] = [float(t[k]) for k in LABELS]
    need(np.all(np.isfinite(a) & (a >= 0)) and np.all(a <= a[..., :1]+1e-8), 'block contents')
    a = np.concatenate([a.sum(4, keepdims=True), a], axis=4)
    b = a.sum(axis=(1, 2))
    need(np.array_equal(a[:, :, :, 0, :, 0], a[:, :, :, 1, :, 0]), 'unpaired')
    need(np.array_equal(b[:, :, 0, 0], [[11592, 11592, 11588]]*2)
         and np.array_equal(b[:, :, 0, 1], [[821, 1810, 822], [824, 1504, 824]]), 'support')
    return a


def statistics(data, out):
    blocks = load_counts(data)
    raw, contrasts, event_gaps, details, drops = [], [], [], [], []
    fam, aux = defaultdict(list), defaultdict(list)
    for j, period in enumerate(PERIODS):
        yearly = blocks[j].sum(axis=1)
        both = yearly.sum(0)
        point = np.concatenate([both[None], both-yearly])
        scores = point[..., 2:]*1000/point[..., :1]
        need(np.isfinite(scores).all(), 'annual deletions')
        start = int(period[:4])
        means = {}
        for span in SPAN:
            sums = 0.
            for y in range(4):
                draw = draws(start+y, 14, span, STORM_SEED)
                sums = sums + np.einsum('bd,dijk->bijk', draw, blocks[j, y], optimize=False)
            with np.errstate(invalid='ignore', divide='ignore'):
                means[span] = 1000*sums[..., 2:]/sums[..., :1]
        for i, e in enumerate(EVENTS):
            for g, group in enumerate(GROUPS):
                n, count = map(int, both[i, g, :2])
                head = dict(period=period, event=e, state=group, n=n, positives=count)
                raw.append(dict(**head, rate=fmt(count/n), **{
                    name: fmt(scores[0, i, g, k]) for k, name in enumerate(LABELS[2:])}))
                for m in SERVICES:
                    for va, vb in PRIMARY:
                        left, right = (INDEX[m+'_'+v]-2 for v in (va, vb))
                        dx = scores[:, i, g, left]-scores[:, i, g, right]
                        row = dict(**head, learner=m, base=va, candidate=vb, gain=fmt(dx[0]),
                                   annual_delete_min=fmt(min(dx[1:])), annual_delete_max=fmt(max(dx[1:])))
                        for yr, val in enumerate(dx[1:]):
                            drops.append(dict(period=period, event=e, state=group, learner=m,
                                base=va, candidate=vb, removed=start+yr, gain=fmt(val)))
                        if m in SERVICES[:2]:
                            for span, a in means.items():
                                f = m+('-conditional' if g else '-marginal')
                                v = a[:, i, g, left]-a[:, i, g, right]
                                fam[f, span].append((len(contrasts), v))
                        contrasts.append(row)
        for m in SERVICES:
            for scale in ('absolute', 'relative'):
                parts = []
                for va, vb in PRIMARY+[('W', 'H')]:
                    left, right, wind = (INDEX[m+'_'+v]-2 for v in (va, vb, 'W'))
                    def change(x):
                        q = x[:, :2, 0, left]-x[:, :2, 0, right]
                        return q if scale == 'absolute' else q/x[:, :2, 0, wind]
                    entry, presence = change(scores)[0]
                    gap = presence-entry
                    parts.append(gap)
                    if m in SERVICES[:2]:
                        for span, a in means.items():
                            u = change(a)
                            aux[m+'-'+scale, span].append((len(event_gaps), u[:, 1]-u[:, 0]))
                    event_gaps.append(dict(period=period, learner=m, scale=scale,
                        base=va, candidate=vb, entry=fmt(entry), presence=fmt(presence), gain=fmt(gap)))
                need(abs(parts[0]+parts[1]-parts[-1]) < 1e-10
                     and abs(parts[2]+parts[3]-parts[-1]) < 1e-10, 'decomposition')
    bands(COLUMNS, fam, contrasts, details)
    bands(COLUMNS, aux, event_gaps, details)
    need(len(details) == 16 and sorted(d['size'] for d in details) == [10]*8+[24]*4+[48]*4, 'families')
    table(out/'state_scores.csv', raw)
    table(out/'state_bands.csv', contrasts)
    table(out/'state_deletions.csv', drops)
    table(out/'state_gaps.csv', event_gaps)
    table(out/'state_families.csv', details)


def warnings(data, out, prefix='', count=126):
    rows1, rows2 = [], []
    for a in rows(data/'daily.csv'):
        v = {k: int(a[k]) for k in list(a)[2:]}
        target = (v['origins']-v['events'])*v['pct']/100
        wt = (target-v['fp_above'])/v['fp_tie']
        need(0 <= wt <= 1 and v['events'] > 0, 'false positive rate')
        hits = v['tp_above']+wt*v['tp_tie']
        rows1.append(dict(period=a['period'], service=a['service'], pct=v['pct'],
                          origins=v['origins'], events=v['events'], expected_false=fmt(target),
                          expected_hits=fmt(hits), recall=fmt(hits/v['events']), tie_weight=fmt(wt)))
    for a in rows(data/'rolling.csv'):
        v = {k: int(a[k]) for k in list(a)[3:]}
        times = np.repeat(np.arange(6, 30), [v['h%d' % k] for k in range(6, 30)])
        need(v['events'] == 103 and len(times) == v['hits'] <= v['alerts']-v['false'], 'onsets')
        rows2.append(dict(period=a['period'], service=a['service'], threshold=a['threshold'],
            origins=v['origins'], negatives=v['negatives'], alerts=v['alerts'], false=v['false'],
            fpr=fmt(v['false']/v['negatives']), events=v['events'], hits=v['hits'],
            recall=fmt(v['hits']/v['events']), median_first_lead=fmt(np.median(times)) if len(times) else '',
            hits_at_least_24h=int((times >= 24).sum())))
    need(len(rows1) == len(rows2) == count, 'alarm cells')
    table(out/(prefix+'daily_recall.csv'), rows1)
    table(out/(prefix+'first_leads.csv'), rows2)


def run(data, out):
    statistics(data, out)
    warnings(data, out)
    print('D2 complete. 24/48 marginal/conditional contrasts per learner, 10 per gap family, 252 alert checks.')


if __name__ == '__main__':
    run(*map(Path, sys.argv[1:]))
