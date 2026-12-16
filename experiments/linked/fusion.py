"""Compare pre-test Kp mixing weights and joint calibration against complete schedules."""
from collections import defaultdict
from datetime import date
from pathlib import Path
import sys
import numpy as np
from feeds import ledger, rows, table, need
from paired import bands, draws, fmt, SPAN, KP_SEED

METHODS = ['native', 'half', 'fifth', 'tuned', 'cal', 'matched', 'joint']
FAMILIES = [('native', 'tuned'), ('tuned', 'joint'), ('matched', 'joint')]


def fusion(folder, out):
    by = ledger(folder, out)
    weights = {(w['clock'], int(w['lead'])): w for w in rows(out/'weights.csv')}
    score, compare, info = [], [], []
    family = defaultdict(list)
    anchor = {}
    for (year, clock, h), group in sorted(by.items()):
        base = date.fromisoformat(group[0]['issue'][:10])
        need(base == anchor.setdefault(year, base), 'shared origin')
        block = np.array([(date.fromisoformat(g['issue'][:10])-base).days//28 for g in group])
        observed = np.array([bool(g['options']) for g in group])
        need(observed.any() == (h < 72), '72 h coverage')
        y = np.array([int(g['truth']) for g in group])
        values = {k: np.array([g[k] for g in group]) for k in METHODS[:-1]}
        values['joint'] = np.array([g['options'][0][2] if g['options'] else g['cal'] for g in group])
        loss = {k: (p-y)**2 for k, p in values.items()}
        for scope, idx in [('complete', np.ones(len(y), dtype=bool)), ('paired', observed)]:
            score.append(dict(year=year, clock=clock, lead=h, scope=scope, n=int(idx.sum()),
                 events=int(y[idx].sum()), available=int(observed.sum()), missing=int((~observed).sum()),
                 weight=weights[clock, h]['weight'],
                 **{k: fmt(v[idx].mean()*1000) if idx.any() else '' for k, v in loss.items()}))
        if h == 72:
            need(np.array_equal(loss['native'], loss['tuned']) and
                 np.array_equal(loss['matched'], loss['joint']), 'no bulletin')
            continue
        nb = int(block.max()) + 1
        for a, b in FAMILIES:
            diff = (loss[a]-loss[b])*1000
            row = dict(year=year, clock=clock, lead=h, base=a, candidate=b, n=len(y),
                       gain=fmt(diff.mean()), paired=fmt(diff[observed].mean()),
                       covered_contrib=fmt(diff[observed].sum()/len(y)),
                       uncovered_contrib=fmt(diff[~observed].sum()/len(y)))
            for span in SPAN:
                w = draws(int(year), nb, span, KP_SEED)
                count = w @ np.bincount(block)
                vals = np.einsum('ij,j->i', w, np.bincount(block, weights=diff)) / count
                need(abs(vals[0]-diff.mean()) < 1.e-8, 'calendar')
                family[a+'-to-'+b, span].append((len(compare), vals))
            compare.append(row)
    bands([], family, compare, info)
    need(len(compare) == 36 and all(d['size'] == 12 for d in info), 'Kp family')
    table(out/'fusion.csv', score)
    table(out/'fusion_bands.csv', compare)
    table(out/'fusion_families.csv', info)
    for a, b in FAMILIES:
        subset = [t for t in compare if t['base'] == a]
        print(a, b, 'positive', sum(float(t['gain']) > 0 for t in subset),
              'both bands above 0', sum(min(float(t['lo28']), float(t['lo56'])) > 0 for t in subset))


if __name__ == '__main__':
    root = Path(sys.argv[1])
    fusion(root/'data', root)
