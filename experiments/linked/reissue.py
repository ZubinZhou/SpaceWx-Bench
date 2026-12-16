"""Optional CPU reproduction from the held year and its preceding annual file only."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from storm import (ROOT, SEEDS, YEARS, sha, bins, hours, labels, require, encode, array_id, locked, CLOCK)
from reconstruct import conv


def pull(cache, year):
    target = np.arange(72, hours(year), 3)
    prefix = bins(cache, year, target[-1]-25, False)
    last = bins(cache, year-1, hours(year-1), False)[-1:]
    x = np.vstack([last, prefix])[target[:, None]+np.arange(-72, -24)]
    clock = locked('clocks.json', CLOCK)[str(year)]
    require(array_id(x.transpose(0, 2, 1)) == clock['test_views']['h48_24B'], 'test histories')
    return target, x


def issue(cache, year):
    t, x = pull(cache, year)
    scale = locked('scales.json', 'df9a02b2248e909a4afc72639532b5622dcafe6bd88a4de810d74e8e98f8c140')[str(year)]
    mu, sd = map(lambda k: np.asarray(scale[k]), ('mu', 'sd'))
    status = (x[:, -24:, 0] <= -50).any(1)
    scores = {}
    for v in 'WSBHL':
        a, b = encode(x, 'H' if v == 'L' else v, mu, sd)
        if v == 'L':
            a[:, 24:-1, ::5] = 0
        folder = ROOT/('route' if v == 'L' else 'data')
        fits = json.loads((folder/'fits.json').read_bytes())
        for seed in SEEDS:
            key = f'{year}_tcn_{v}_{seed}'
            file = folder/'weights'/(key+'.npz')
            require(sha(file) == fits[key]['weights'], 'checkpoint')
            with np.load(file, allow_pickle=False) as params:
                require('p' not in params.files, 'unexpected prediction array')
                scores[f's{seed}_{v}'] = conv(params, (a, b))
        scores['TCN_'+v] = np.mean([scores[f's{s}_{v}'] for s in SEEDS], axis=0)
    require(all(z.shape == (len(t), 3) and np.all((z >= 0) & (z <= 1)) for z in scores.values()), 'probability')
    pin = array_id(np.array([scores[k] for k in sorted(scores)]))
    print(year, 'forecast digest', pin, flush=True)
    return t, status, scores


def grade(cache, year, outputs):
    t, active, scores = outputs
    raw = bins(cache, year, hours(year), False)
    # The last target cannot be scored at 6-30 h. Padding protects only its unused column.
    data = np.zeros((len(raw)+3, 6))
    data[:len(raw), :5] = raw
    y = labels(data, t)[:, 2:]
    block = (t-24)//672
    maxima = []
    for name in ('data', 'route'):
        with (ROOT/name/'blocks.csv').open(encoding='utf8') as f:
            groups = list(csv.DictReader(f))
        for j, event in enumerate(['entry', 'presence', 'ahead']):
            take = [r for r in groups if r['year'] == str(year) and r['event'] == event]
            for level in [False, True]:
                for index in range(14):
                    mask = (active == level) & (block == index)
                    if j == 2:
                        mask[-1] = False
                    chosen = [r for r in take if int(r['block']) == index
                              and (int(r['recent' if name == 'data' else 'state']) > 0) == level]
                    n = sum(int(r['n']) for r in chosen)
                    require(n == mask.sum() and y[mask, j].sum() == sum(int(r['positive']) for r in chosen),
                            'verification')
                    for k, z in scores.items():
                        if k.endswith('_L') != (name == 'route'):
                            continue
                        b = np.sum((z[mask, j]-y[mask, j])**2)
                        expected = sum(float(r[k]) for r in chosen)
                        maxima.append(abs(b-expected)/max(1, n))
    require(len(maxima) == 1680 and max(maxima) <= 1.e-5, 'block Brier disagreement')
    print(year, len(maxima), 'comparisons, largest block-mean difference', max(maxima))
    return dict(year=year, fits=15, comparisons=len(maxima), max_abs_block_Brier=max(maxima))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cache', type=Path)
    ap.add_argument('years', nargs='+', choices=YEARS, type=int)
    ap.add_argument('--receipt', type=Path)
    cfg = ap.parse_args()
    issued = {yr: issue(cfg.cache, yr) for yr in cfg.years}
    checked = [grade(cfg.cache, yr, z) for yr, z in issued.items()]
    if cfg.receipt:
        cfg.receipt.open('x').write(json.dumps(checked, allow_nan=False, indent=2)+'\n')
