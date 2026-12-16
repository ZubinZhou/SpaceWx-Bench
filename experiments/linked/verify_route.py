"""Second scorer. Count nonexcluded onset hours by direct logical tests on the visible prefix."""
import argparse
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import numpy as np
from verify_storm import demand, csv_in, y_pred, check_alerts
from export_storm import pack


def score(cfg):
    all_rows = csv_in(cfg.summary/'blocks.csv')
    extra = json.loads((cfg.summary/'sealed.json').read_bytes())
    base = argparse.Namespace(fits=cfg.old, out=cfg.main)
    checked = 0
    for first in [1993, 2022]:
        records = []
        for y in range(first, first+4):
            v = y_pred(base, y)
            cases = defaultdict(list)
            new = []
            for s in [11, 37, 71]:
                k = f'{y}_tcn_L_{s}'
                path = cfg.fits/(k+'.npz')
                demand(hashlib.sha256(path.read_bytes()).hexdigest() == extra[k], 'L changed')
                with np.load(path, allow_pickle=False) as n:
                    pred = n['p']
                v[f's{s}_L'] = pred
                new.append(pred)
            v['TCN_L'] = sum(new)/3
            d = [int(line.split()[40]) for line in (cfg.cache/f'omni2_{y}.dat').read_bytes().splitlines()]
            for i, u in enumerate(range(48, len(d)-24, 3)):
                seen = [k for k in range(u-25, u-1) if d[k] <= -50]
                state = 2 if d[u-2] <= -50 else int(len(seen) > 0)
                for j, name in enumerate(['entry', 'presence', 'ahead']):
                    t = u+6*(j == 2)
                    if t+24 > len(d):
                        continue
                    # A visible activity in [r-24,r) rules out a qualifying hour r.
                    risk = {r for r in range(t, t+24) if not any(k >= r-24 for k in seen)}
                    hits = [r for r in range(t, t+24) if d[r] <= -50 < min(d[r-24:r])]
                    demand(len(hits) <= 1 and risk.issuperset(hits), 'eligibility')
                    label = int(min(d[t:t+24]) <= -50) if j == 1 else int(bool(hits))
                    pred = {k: p[i, j] for k, p in v.items()}
                    if j != 1:
                        for mod in ['TCN', 'tree']:
                            pred[mod+'_Q'] = pred[mod+'_W']*(len(risk)/24.)
                    if j == 2:
                        ext = {k: pred[k] for k in pred if k.endswith(('_L', '_Q'))}
                        records.append((y, u, hits[0] if hits else None, ext))
                    cases[u//672, state, name].append((len(risk), label, pred))
            for row in all_rows:
                if int(row['year']) != y:
                    continue
                idx = (int(row['block']), int(row['state']), row['event'])
                use = cases[idx]
                demand(int(row['n']) == len(use) and int(row['positive']) == sum(t[1] for t in use), 'support')
                if row['event'] != 'presence':
                    demand(int(row['possible_hours']) == sum(t[0] for t in use), 'opportunity')
                for model in list(row)[7:]:
                    if row['event'] == 'presence' and model.endswith('_Q'):
                        demand(row[model] == '', 'inapplicable')
                        continue
                    total = sum((pred[model]-b)**2 for _, b, pred in use)
                    demand(abs(float(row[model])-total) < 1e-10, 'loss')
                    checked += 1
        check_alerts(argparse.Namespace(out=cfg.summary), f'{first}-{str(first+3)[-2:]}', records, 6)
    demand(checked == 8*14*3*(3*27-2), 'block coverage')
    print('Independent check of routed histories and feasible hours', checked, 'loss sums and 72 warning comparisons')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in ['cache', 'old', 'main', 'fits', 'audits', 'summary']:
        p.add_argument(key, type=Path)
    p.add_argument('--pack', dest='dest', type=Path)
    args = p.parse_args()
    score(args)
    if args.dest:
        pack(args, extra=True)
