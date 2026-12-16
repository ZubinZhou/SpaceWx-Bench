"""Independent checks from aggregate D2 blocks. No fit or primary statistics imports."""
from collections import defaultdict
import sys
import csv
import json
import hashlib
from pathlib import Path
from statistics import median
import numpy as np
from verify_bands import draw_indices, resample, validate

HERE = Path(__file__).resolve().parent


def read(f):
    with f.open(encoding='utf8', newline='') as stream:
        return list(csv.DictReader(stream))


def check_file(path, identity):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == identity, path


def verify_seals(d, extra=False):
    j = lambda k: json.loads((d/(k+'.json')).read_bytes())
    fits, checks, sealed = map(j, ('fits', 'cpu', 'sealed'))
    assert set(fits) <= set(sealed) == set(checks)
    assert len(fits) == (24 if extra else 128)
    assert len(sealed) == len(fits) + (0 if extra else 8)
    params = 0
    for k in checks:
        if k.endswith('_P'):
            assert checks[k] == 0
            continue
        a = fits[k]
        assert k == '{year}_{model}_{view}_{seed}'.format(**a)
        assert a['bundle'] == sealed[k] and a['test'] in [2896, 2904]
        for name, sha256 in a['code'].items():
            check_file(HERE/name, sha256)
        if a['model'] == 'tree':
            assert not extra and checks[k] == 0. and a['steps'] == 300
            continue
        assert a['model'] == 'tcn' and 0 <= checks[k] <= 3e-5
        assert a['view'] in ('L' if extra else 'WSBH') and a['seed'] in (11, 37, 71)
        assert a['steps'] == 384 and len(a['losses']) == 12 and np.isfinite(a['losses']).all()
        rng = np.random.default_rng(a['seed'])
        assert a['orders'] == [hashlib.sha256(rng.permutation(a['train']).astype('<f8').tobytes()).hexdigest()
                               for _ in range(12)]
        weights = d/'weights'/(k+'.npz')
        check_file(weights, a['weights'])
        with np.load(weights, allow_pickle=False) as model:
            assert len(model.files) == 30 and 'p' not in model.files
            assert sum(model[t].size for t in model) == a['parameters']
            assert all(model[t].dtype.str == '<f4' and np.isfinite(model[t]).all() for t in model)
        params += 1
    assert params == (24 if extra else 96)
    print('Checked', params, 'TCN parameter sets, max audited CPU error', max(checks.values()))


def alarm_checks(data, out, prefix=''):
    for k, g in zip(('daily', 'rolling'), ('daily_recall', 'first_leads')):
        raw, reported = read(data/(k+'.csv')), read(out/(prefix+g+'.csv'))
        assert len(raw) == len(reported)
        for x, y in zip(raw, reported):
            assert (x['period'], x['service']) == (y['period'], y['service'])
            if k == 'daily':
                fp100 = int(x['pct'])*(int(x['origins'])-int(x['events']))
                a = (fp100-100*int(x['fp_above']))/(100*int(x['fp_tie']))
                assert 0 <= a <= 1 and abs(float(y['tie_weight'])-a) < 6e-9
                hits = int(x['tp_above'])+int(x['tp_tie'])*a
            else:
                leads = [i for i in range(6, 30) for _ in range(int(x['h%d' % i]))]
                hits = len(leads)
                assert sum(h >= 24 for h in leads) == int(y['hits_at_least_24h'])
                assert int(x['hits']) == hits == int(y['hits'])
                assert (float(y['median_first_lead']) == median(leads)) if leads else not y['median_first_lead']
                assert abs(float(y['fpr'])-int(x['false'])/int(x['negatives'])) < 6e-9
            assert abs(float(y['recall'])-hits/int(x['events'])) < 6e-9


def verify(data, out, check=True):
    if check:
        verify_seals(data)
    alarm_checks(data, out)
    observations = read(data/'blocks.csv')
    assert len(observations) == 672
    fields = list(observations[0])[4:]
    groups = defaultdict(list)
    for record in observations:
        groups[(int(record['year']), record['event'], record['recent'])].append(record)
    statistics = defaultdict(list)
    for p in ['1993-96', '2022-25']:
        start = int(p[:4])
        for st, ids in [('quiet', '0'), ('active', '1'), ('all', '01')]:
            by = {}
            for name in ['presence', 'entry', 'ahead']:
                annual = []
                for year in range(start, start+4):
                    arr = np.zeros((14, len(fields)))
                    for state in ids:
                        values = groups[year, name, state]
                        assert len(values) == 14
                        for row in values:
                            arr[int(row['block'])] += [float(row[x]) for x in fields]
                    annual.append(arr)
                ref = sum(annual).sum(0)
                reported = next(t for t in read(out/'state_scores.csv')
                                if (t['state'], t['event'], t['period']) == (st, name, p))
                assert ref[0] == int(reported['n']) and ref[1] == int(reported['positives'])
                assert abs(ref[1]/ref[0]-float(reported['rate'])) < 6e-9
                for i, key in enumerate(fields[2:], 2):
                    assert abs(ref[i]/ref[0]*1000-float(reported[key])) < 6e-9
                by[name, 0] = np.array([ref-x.sum(0) for x in annual])
                for length in (28, 56):
                    by[name, length] = sum(resample(mat, draw_indices(121693, start+i, 14, length), length)
                                           for i, mat in enumerate(annual))
            for t in read(out/'state_bands.csv'):
                if t['period'] != p or t['state'] != st:
                    continue
                k = t['learner']
                i, j = [fields.index(k+'_'+t[c]) for c in ['base', 'candidate']]
                for length in (0, 28, 56):
                    x = by[t['event'], length]
                    values = 1000*(x[:, i]-x[:, j])/x[:, 0]
                    if not length:
                        assert abs(values.min()-float(t['annual_delete_min'])) < 6e-9
                        assert abs(values.max()-float(t['annual_delete_max'])) < 6e-9
                    elif k in ('tree', 'TCN'):
                        f = k+('-marginal' if st == 'all' else '-conditional')
                        statistics[f, length].append((t, values))
                    else:
                        assert abs(values[0]-float(t['gain'])) < 6e-9 and not t['lo28']
            if st != 'all':
                continue
            for t in read(out/'state_gaps.csv'):
                if t['period'] != p:
                    continue
                k = t['learner']
                i, j, w = [fields.index(k+'_'+v) for v in (t['base'], t['candidate'], 'W')]
                for length in (28, 56):
                    diffs = []
                    for event in ['entry', 'presence']:
                        x = by[event, length]
                        denom = x[:, 0]/1000 if t['scale'] == 'absolute' else x[:, w]
                        diffs.append((x[:, i]-x[:, j])/denom)
                        assert abs(float(t[event])-diffs[-1][0]) < 6e-9
                    delta = diffs[1]-diffs[0]
                    if k in ('tree', 'TCN'):
                        statistics[k+'-'+t['scale'], length].append((t, delta))
                    else:
                        assert abs(float(t['gain'])-delta[0]) < 6e-9 and not t['lo28']
    print('D2 independent paired band checks', validate(statistics, read(out/'state_families.csv')))


if __name__ == '__main__':
    assert __debug__, 'run without -O'
    verify(*map(Path, sys.argv[1:]))
