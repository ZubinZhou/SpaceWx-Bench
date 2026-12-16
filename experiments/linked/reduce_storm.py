"""Score only after sealing ALL panels. Export sufficient statistics, never case records."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from storm import YEARS, VIEWS, SEEDS, hours, bins, sha, ROOT, require, labels, array_id

GROUPS = {'1993-96': YEARS[:4], '2022-25': YEARS[4:]}
MODELS = (['P'] + [j+'_'+v for j in ('tree', 'TCN', 's11', 's37', 's71') for v in VIEWS])
EVENTS = ('entry', 'presence', 'ahead')
BLOCK = 28


def save(path, head, data):
    with path.open('x', newline='', encoding='utf8') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(head)
        writer.writerows(data)


def seal(src, path):
    rows = {}
    for y in YEARS:
        rows[str(y)+'_P'] = sha(src/f'{y}_P.npz')
        for v in VIEWS:
            for m, seeds in [('tree', [11]), ('tcn', SEEDS)]:
                for seed in seeds:
                    k = f'{y}_{m}_{v}_{seed}'
                    z = json.loads((src/(k+'.json')).read_bytes())
                    require(all(sha(ROOT/i) == s for i, s in z['code'].items())
                            and z['bundle'] == sha(src/(k+'.npz')), 'receipt')
                    rows[k] = z['bundle']
    require(len(rows) == 136, 'complete')
    with path.open('x') as stream:
        stream.write(json.dumps(rows, sort_keys=True, indent=2)+'\n')


def read_set(src, manifest, y):
    def get(k):
        name = str(y)+'_'+k
        f = src/(name+'.npz')
        require(sha(f) == manifest[name], 'sealed')
        with np.load(f, allow_pickle=False) as d:
            q = d['p']
        if k != 'P':
            record = json.loads((src/(name+'.json')).read_bytes())
            require(array_id(q) == record['predictions'], 'prediction digest')
        return q
    pred = {'P': get('P')}
    for v in VIEWS:
        pred['tree_'+v] = get('tree_'+v+'_11')
        for s in SEEDS:
            pred['s%d_%s' % (s, v)] = get(f'tcn_{v}_{s}')
        pred['TCN_'+v] = np.stack([pred['s%d_%s' % (s, v)] for s in SEEDS]).mean(0)
    forecasts = np.stack([pred[k] for k in MODELS], axis=2)
    require(np.all((0 <= forecasts) & (forecasts <= 1)), 'forecast')
    return forecasts


def verify_year(cache, src, manifest, year):
    pred = read_set(src, manifest, year)
    n = hours(year)
    raw = bins(cache, year, n, False)
    active = raw[:, 0] <= -50
    onset = np.where(active[24:] &
                     (np.lib.stride_tricks.sliding_window_view(active, 25)[:, :-1].sum(1) == 0))[0]+24
    t = np.arange(72, n, 3)
    issue = t-24
    latest = issue-2
    recent = active[latest[:, None]-np.arange(24)].any(1)
    start = issue[:, None] + [0, 0, 6]
    valid = start+24 <= n
    mark = np.searchsorted(onset, start)
    event = np.r_[onset, 2*n][mark]
    truth = event < start+24
    truth[:, 1] = active[issue[:, None]+np.arange(24)].any(1)
    require(valid[:, :2].all() and (~valid[:, 2]).sum() == 1 and not valid[-1, 2]
            and truth.shape == pred.shape[:2] and np.all(np.diff(onset) > 24)
            and np.all(truth[:, 0] <= truth[:, 1]), 'label support')
    check = labels(np.column_stack([raw, np.zeros(n)]), t[:-1])[:, 2:]
    require(np.array_equal(check, truth[:-1]), 'label definition')
    block = issue//(BLOCK*24)
    table = []
    for j, event_name in enumerate(EVENTS):
        loss = (pred[:, j]-truth[:, j, None])**2
        for level in [0, 1]:
            for b in range(14):
                ok = valid[:, j] & (recent == level) & (block == b)
                table.append([year, b, event_name, level, int(ok.sum()), int(truth[ok, j].sum()),
                              *[format(x, '.15g') for x in loss[ok].sum(0)]])
    key = valid[:, 2]
    distinct = [len(np.unique(event[truth[:, j] & valid[:, j], j])) for j in (0, 2)]
    counts = [year, int(valid[:, 0].sum()), int(key.sum()), *truth[:, :2].sum(0), int(truth[key, 2].sum()),
              *distinct, int(recent.sum()), len(onset)]
    return table, counts, (issue[key], np.where(truth[key, 2], event[key, 2], -1), pred[key, 2])


def warnings(period, panels, models=MODELS):
    """Disjoint 00 UTC windows and all rolling windows, with separate denominators."""
    issue = np.concatenate([i for i, _, _ in panels])
    event = np.concatenate([np.where(e >= 0, e+10000*k, -1) for k, (_, e, _) in enumerate(panels)])
    origin = np.concatenate([i+10000*k for k, (i, _, _) in enumerate(panels)])
    p = np.vstack([p for _, _, p in panels])
    daily = issue%24 == 0
    y = event[daily] >= 0
    storms = np.unique(event[event >= 0])
    require(len(set(event[daily & (event >= 0)])) == sum(y) and np.all(
        ((event-origin >= 6) & (event-origin < 30)) | (event < 0)), 'distinct or lead')
    roc, lead = [], []
    for j, name in enumerate(models):
        d = p[daily, j]
        neg = np.sort(d[~y])[::-1]
        for pct in [1, 5, 10]:
            cutoff = neg[(len(neg)*pct)//100]
            f = int(np.sum(neg > cutoff))
            tf = int(np.sum(neg == cutoff))
            tp = int(np.sum(d[y] > cutoff))
            tie = int(np.sum(d[y] == cutoff))
            roc.append([period, name, pct, len(y), int(y.sum()), f, tf, tp, tie])
        for cut in [.1, .2, .5]:
            alarm = p[:, j] >= cut
            hit = alarm & (event >= 0)
            first = np.full(len(storms), -1)
            np.maximum.at(first, np.searchsorted(storms, event[hit]), event[hit]-origin[hit])
            lead.append([period, name, cut, len(event), int(np.sum(event == -1)),
                         int(np.sum(alarm)), int(np.sum(alarm & (event == -1))),
                         len(storms), int(np.sum(first > 0)), *np.bincount(first[first > 0], minlength=30)[6:30]])
    return roc, lead


def reduce(args):
    out = args.out
    src = args.fits
    out.mkdir(exist_ok=False, parents=True)
    seal(src, out/'sealed.json')
    files = json.loads((out/'sealed.json').read_bytes())
    scores, counts, roc, alerts = [], [], [], []
    for period, years in GROUPS.items():
        panels = []
        for year in years:
            a, b, c = verify_year(args.cache, src, files, year)
            scores.extend(a)
            counts.append(b)
            panels.append(c)
        d, e = warnings(period, panels)
        roc.extend(d)
        alerts.extend(e)
    save(out/'blocks.csv', ['year', 'block', 'event', 'recent', 'n', 'positive', *MODELS], scores)
    save(out/'support.csv', ['year', 'n', 'ahead_n', 'entry', 'presence', 'ahead', 'distinct_entry',
                             'distinct_ahead', 'recent', 'year_onsets_after_day_one'], counts)
    save(out/'daily.csv', ['period', 'service', 'pct', 'origins', 'events', 'fp_above', 'fp_tie',
                           'tp_above', 'tp_tie'], roc)
    save(out/'rolling.csv', ['period', 'service', 'threshold', 'origins', 'negatives', 'alerts',
                             'false', 'events', 'hits', *['h%d' % i for i in range(6, 30)]], alerts)
    print('Reduced', len(files), 'prediction sets into', len(scores), 'blocks and', len(roc)+len(alerts), 'alert checks')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ('cache', 'fits', 'out'):
        ap.add_argument(arg, type=Path)
    reduce(ap.parse_args())
