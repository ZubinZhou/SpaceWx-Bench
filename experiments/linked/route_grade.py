"""Audit L on CPU, form the opportunity forecasts, then score the locked predictions."""
import argparse
import json
from pathlib import Path
import numpy as np
import reconstruct as second
from storm import sha, array_id, fold, summary, ROOT, SEEDS, YEARS, bins, hours, require
from reduce_storm import read_set, save, warnings, MODELS, GROUPS, EVENTS

EXTRA = ['TCN_L', 's11_L', 's37_L', 's71_L', 'TCN_Q', 'tree_Q']


def dump(path, obj):
    path.open('x').write(json.dumps(obj, allow_nan=False, sort_keys=True, indent=2)+'\n')


def audit_l(args):
    args.audits.mkdir(exist_ok=False, parents=True)
    checks = {}
    for yr in YEARS:
        a, y, test = second.history(args.cache, yr)
        loc, sd = np.nanmean(a, (0, 1)), np.nanstd(a, (0, 1))
        # Reconstruct by removing 23 samples from H. The training path adds one to S.
        z, state = second.features(test, 'H', loc, sd)
        z[:, 24:47, ::5] = 0
        require(np.array_equal(z[:, -1, 0], state[:, 0]), 'same last value')
        for seed in SEEDS:
            k = f'{yr}_tcn_L_{seed}'
            source = json.loads((args.old/(k.replace('_L_', '_S_')+'.json')).read_bytes())
            m = json.loads((args.fits/(k+'.json')).read_bytes())
            path = args.fits/(k+'.npz')
            require(all(sha(ROOT/item) == v for item, v in m['code'].items())
                    and sha(path) == m['bundle'] and m['steps'] == 384 and
                    all(m[t] == source[t] for t in ['seed', 'year', 'steps', 'orders',
                                                  'train', 'test', 'parameters']), 'receipt')
            with np.load(path, allow_pickle=False) as f:
                pred = second.conv(f, (z, state))
                require(second.digest(f['p']) == m['predictions'], 'probability seal')
                checks[k] = float(np.max(abs(pred-f['p'])))
                require(checks[k] <= 3e-5, 'CPU')
        print(yr, 'max CPU error so far', max(checks.values()), flush=True)
    dump(args.audits/'L.json', {'checks': checks})


def issue(args):
    # Input history, prior sealed forecasts and extra L files. No event labels.
    out = args.summary
    out.mkdir(exist_ok=False, parents=True)
    original = json.loads((args.main/'sealed.json').read_bytes())
    issued, seal, cert = {}, {}, []
    for yr in YEARS:
        test = fold(args.cache, yr)[2]
        age = summary(test)[:, 2].astype(int)
        state = np.where(age == 0, 2, (age < 24).astype(int))
        all_probs = read_set(args.old, original, yr)
        v = {k: all_probs[:, :, i] for i, k in enumerate(MODELS)}
        found = []
        for s in SEEDS:
            name = f'{yr}_tcn_L_{s}'
            f = args.fits/(name+'.npz')
            seal[name] = sha(f)
            receipt = json.loads((args.fits/(name+'.json')).read_bytes())
            require(seal[name] == receipt['bundle'] and
                    all(sha(ROOT/file) == sig for file, sig in receipt['code'].items()), 'identity')
            with np.load(f, allow_pickle=False) as stream:
                pred = stream['p']
            require(array_id(pred) == receipt['predictions'], 'prediction')
            v[f's{s}_L'] = pred
            found.append(pred)
        v['TCN_L'] = np.mean(found, axis=0)
        allowed = np.minimum(24, age[:, None]+[1, 24, 7])
        for model in ['TCN', 'tree']:
            v[model+'_Q'] = v[model+'_W']*(allowed/24)
        data = np.stack([v[k] for k in MODELS+EXTRA], axis=2)
        require(np.all((0 <= data) & (data <= 1)), 'probabilities')
        issued[yr] = data, allowed, state
        cert.append([yr, len(test), array_id(data), array_id(allowed), array_id(state)])
    require(len(seal) == 24, 'all seeds')
    dump(out/'sealed.json', seal)
    save(out/'challenge.csv', ['year', 'issued', 'predictions', 'eligible_hours', 'state'], cert)
    return issued


def grade(args, issued):
    out = args.summary
    (out/'support.csv').open('xb').write((args.main/'support.csv').read_bytes())
    block_rows, daily, rolling = [], [], []
    for period, years in GROUPS.items():
        panels = []
        for yr in years:
            pred, opportunity, state = issued[yr]
            d = bins(args.cache, yr, hours(yr), False)[:, 0]
            active = d <= -50
            ix = np.where(active)[0]
            onset = ix[np.r_[True, np.diff(ix) > 24]]
            onset = onset[onset >= 24]
            origin = np.arange(48, len(d)-24, 3)
            start = origin[:, None]+[0, 0, 6]
            next_hit = np.r_[onset, 2*len(d)][np.searchsorted(onset, start)]
            y = next_hit < start+24
            y[:, 1] = active[origin[:, None]+np.arange(24)].any(1)
            known = start+24 <= len(d)
            for j, name in enumerate(EVENTS):
                for group in range(3):
                    for i in range(14):
                        keep = (state == group) & (origin//672 == i) & known[:, j]
                        totals = ((pred[keep, j]-y[keep, j, None])**2).sum(0)
                        scores = [format(v, '.15g') for v in totals]
                        if j == 1:
                            scores[-2:] = ['', '']
                        block_rows.append([yr, i, name, group, int(keep.sum()), int(y[keep, j].sum()),
                             int(opportunity[keep, j].sum()) if j != 1 else '', *scores])
            mask = known[:, 2]
            panels.append((origin[mask], np.where(y[mask, 2], next_hit[mask, 2], -1),
                           pred[mask, 2, -len(EXTRA):]))
        a, b = warnings(period, panels, EXTRA)
        daily.extend(a)
        rolling.extend(b)
    save(out/'blocks.csv', ['year', 'block', 'event', 'state', 'n', 'positive',
         'possible_hours', *MODELS, *EXTRA], block_rows)
    for k, rows in [('daily', daily), ('rolling', rolling)]:
        # Use only the column schema of the base tables.
        head = (args.main/(k+'.csv')).read_text().splitlines()[0].split(',')
        save(out/(k+'.csv'), head, rows)
    print('Route blocks', len(block_rows), 'alert checks', len(daily)+len(rolling))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in ['cache', 'old', 'main', 'fits', 'audits', 'summary']:
        p.add_argument(key, type=Path)
    p.add_argument('--skip-cpu', action='store_true')
    cfg = p.parse_args()
    if not cfg.skip_cpu:
        audit_l(cfg)
    grade(cfg, issue(cfg))
