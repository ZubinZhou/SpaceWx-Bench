"""Rebuild training choices from raw participant inputs. Audit weighted Kp scores."""
import sys
import csv
import math
import json
import hashlib
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np
from verify_bands import draw_indices, resample, validate


def read(path):
    with path.open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def audit(out):
    src = out/'data'
    sys.path.insert(0, str(src/'experiments/replication'))
    import task
    import example
    models = {(x['clock'], str(x['lead'])): x['models'] for x in
              json.loads((src/'reference/forecasts/exceedance/seal.json').read_bytes())['parameters']}
    data = task.histories(src/'reference')
    train = task.truth(True)
    truth = task.truth(False)
    reports = task.candidates()
    roster = defaultdict(list)
    for t in task.roster(True):
        when, target, k, mode = task.key(t)
        assert target < '2025' and when < target and target in train
        source = 'wmo' if mode == 'wmo' else 'ncei'
        _, _, _, val = task.latest(reports[target, source], when, mode, True)
        if val:
            roster[mode, k].append((float(data[when, k]['native']), int(int(val) >= 15), train[target]))
    weights = {}
    for x in read(out/'weights.csv'):
        k = x['clock'], x['lead']
        path = out/'views'/k[0]/k[1]/'train.csv'
        assert hashlib.sha256(path.read_bytes()).hexdigest() == x['train_sha256']
        assert len(roster[k]) == int(x['n'])
        frozen = 0
        if roster[k]:
            p, q, y = np.array(roster[k]).T
            frozen = np.clip(np.linalg.lstsq((q-p)[:, None], y-p, rcond=None)[0][0], 0, 1)
        assert abs(frozen-float(x['weight'])) < 1e-12
        weights[k] = frozen
    assert len(weights) == 9
    rows = defaultdict(list)
    spec = json.loads((out/'seal.json').read_bytes())
    for path, digest in spec['files'].items():
        assert hashlib.sha256((out/path).read_bytes()).hexdigest() == digest
    for t in task.roster():
        when, target, k, mode = task.key(t)
        srcname = 'wmo' if mode == 'wmo' else 'ncei'
        _, _, _, val = task.latest(reports[target, srcname], when, mode, False)
        p = float(data[when, k]['native'])
        m = models[mode, k]
        a = p if not val else int(int(val) >= 15)
        alpha = weights[mode, k]
        joint = example.predict(dict(native=p, kp_thirds=val), m)
        r = example.predict(dict(native=p, kp_thirds=''), m)
        ref = r
        if val:
            q = min(max(p, 1.e-6), 1-1.e-6)
            b = m['matched']
            ref = 1/(1+math.exp(-b['intercept']-b['coef'][0]*math.log(q/(1-q))))
        scores = np.array([p, (a+p)*.5, p*.8+a*.2, (1-alpha)*p+alpha*a, r, ref, joint])
        rows[when[:4], mode, k].append((datetime.fromisoformat(when), bool(val),
                                        truth[target], (scores-truth[target])**2))
    assert sum(map(len, rows.values())) == 43416
    index = lambda t: (t['year'], t['clock'], t['lead'])
    old = {(*index(t), t['scope']): t for t in read(src/'experiments/decisions/results/comparison.csv')}
    names = ['native', 'half', 'fifth', 'tuned', 'cal', 'matched', 'joint']
    for t in read(out/'fusion.csv'):
        group = rows[index(t)]
        valid = [r for r in group if r[1] or t['scope'] == 'complete']
        ref = old[(*index(t), t['scope'])]
        assert len(valid) == int(t['n']) == int(ref['n'])
        assert sum(r[2] for r in valid) == int(t['events'])
        if not valid:
            assert all(not t[k] for k in names)
            continue
        b = np.mean([r[3] for r in valid], axis=0)
        assert max(abs(float(t[k])-1000*v) for k, v in zip(names, b)) < 6e-9
        assert max(abs(float(ref[k])-b[i]) for k, i in
                   [('native', 0), ('blend', 1), ('matched', 5), ('calibrated', 6)]) < 1.e-12
    stats = defaultdict(list)
    for t in read(out/'fusion_bands.csv'):
        group = rows[index(t)]
        first = group[0][0]
        a, b = t['base'], t['candidate']
        diff = [1000*(z[names.index(a)]-z[names.index(b)]) for _, _, _, z in group]
        ok = np.array([x[1] for x in group])
        assert abs(np.mean(np.asarray(diff)[ok])-float(t['paired'])) < 6e-9
        assert abs(np.sum(np.asarray(diff)[~ok])/len(group)-float(t['uncovered_contrib'])) < 6e-9
        bins = [(r[0]-first).days//28 for r in group]
        matrix = np.zeros((max(bins)+1, 2))
        for i, d in zip(bins, diff):
            matrix[i] += (1, d)
        for span in (28, 56):
            idx = draw_indices(121625, t['year'], len(matrix), span)
            n, delta = resample(matrix, idx, span).T
            stats[a+'-to-'+b, span].append((t, delta/n))
    print('Independent Kp checks passed for 9 weights, 43,416 cases, both supports and',
          validate(stats, read(out/'fusion_families.csv')), 'bands.')


if __name__ == '__main__':
    assert __debug__, 'run without -O'
    audit(Path(sys.argv[1]))
