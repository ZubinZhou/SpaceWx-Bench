"""Independent scoring of issued probability files against hourly events.

No imports from the other paths. Use only after all forecasts are sealed.
"""
import argparse
import calendar
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent


def demand(flag, msg):
    if not flag:
        raise ValueError(msg)


def csv_in(file):
    return list(csv.DictReader(file.read_text('utf-8').splitlines()))


def y_pred(args, year):
    seal = json.loads((args.out/'sealed.json').read_bytes())
    def one(name):
        k = str(year)+'_'+name
        path = args.fits/(k+'.npz')
        demand(hashlib.sha256(path.read_bytes()).hexdigest() == seal[k], 'changed prediction file')
        return np.load(path, allow_pickle=False)['p']
    result = {'P': one('P')}
    for v in ['H', 'B', 'W', 'S']:
        result['tree_'+v] = one(f'tree_{v}_11')
        seeds = [11, 37, 71]
        scores = []
        for seed in seeds:
            a = one(f'tcn_{v}_{seed}')
            result[f's{seed}_{v}'] = a
            scores.append(a)
        result['TCN_'+v] = (scores[0]+scores[1]+scores[2])/3.
    return result


def year_data(args, year):
    data = (args.cache/('omni2_%s.dat' % year)).read_bytes()
    digest = json.loads((ROOT/'years.json').read_bytes())[str(year)]
    demand(hashlib.sha256(data).hexdigest() == digest, 'source digest')
    d = [int(line.split()[40]) for line in data.splitlines()]
    demand(len(d) == (365+int(calendar.isleap(year)))*24 and max(d) < 99999, 'grid')
    storms = {k for k in range(24, len(d)) if d[k] <= -50 < min(d[k-24:k])}
    pred = y_pred(args, year)
    kept = defaultdict(list)
    distinct = [set(), set(), set()]
    alerts = []
    levels = 0
    issues = list(range(48, len(d)-24, 3))
    for j, u in enumerate(issues):
        recent = int(min(d[u-25:u-1]) <= -50)
        levels += recent
        for i, key in enumerate(['entry', 'presence', 'ahead']):
            t = u+6*int(i == 2)
            if t+24 > len(d):
                continue
            hits = storms.intersection(range(t, t+24))
            demand(len(hits) <= 1, 'duplicate event in 24 hours')
            distinct[i] |= hits
            truth = int(min(d[t:t+24]) <= -50) if i == 1 else int(bool(hits))
            kept[(u//672, key, recent)].append((j, truth))
            if i == 2:
                alerts.append((year, u, next(iter(hits), None), {m: pred[m][j, i] for m in pred}))
    checks = 0
    events = [0, 0, 0]
    for row in csv_in(args.out/'blocks.csv'):
        if int(row['year']) != year:
            continue
        i = ['entry', 'presence', 'ahead'].index(row['event'])
        idx = (int(row['block']), row['event'], int(row['recent']))
        terms = kept[idx]
        n = sum(k for _, k in terms)
        demand(int(row['n']) == len(terms) and int(row['positive']) == n, 'support')
        events[i] += n
        for m in pred:
            total = sum((p-pred[m][j, i])**2 for j, p in terms)
            demand(abs(float(row[m])-total) < 1e-10, 'loss '+str(idx))
            checks += 1
    support = next(rec for rec in csv_in(args.out/'support.csv') if int(rec['year']) == year)
    demand(tuple(map(int, support.values())) == (year, len(issues), len(alerts), *events,
           len(distinct[0]), len(distinct[2]), levels, len(storms)), 'onset count')
    demand(len(alerts)+1 == len(issues) and checks == 14*3*2*21, 'full schedule')
    return alerts, events, checks


def check_alerts(args, period, records, n_models=21):
    chk = 0
    daily = [t for t in records if t[1]%24 == 0]
    for row in csv_in(args.out/'daily.csv'):
        if row['period'] != period:
            continue
        by_score = defaultdict(Counter)
        for y, u, event, scores in daily:
            by_score[scores[row['service']]][event is not None] += 1
        nf = sum(t[2] is None for t in daily)
        req = nf*int(row['pct'])
        fp, tp = 0, 0
        for val in sorted(by_score, reverse=True):
            n, k = by_score[val][False], by_score[val][True]
            if 100*(fp+n) > req:
                break
            fp += n
            tp += k
        demand(tuple(map(int, list(row.values())[3:])) == (len(daily), len(daily)-nf, fp, n, tp, k), 'ROC')
        chk += 1
    for row in csv_in(args.out/'rolling.csv'):
        if row['period'] != period:
            continue
        distinct, first = set(), {}
        negative = nf = total = 0
        for y, u, event, scores in records:
            if event is None:
                negative += 1
            else:
                distinct.add((y, event))
            if scores[row['service']] >= float(row['threshold']):
                total += 1
                if event is None:
                    nf += 1
                else:
                    first.setdefault((y, event), event-u)
        hist = Counter(first.values())
        demand(tuple(map(int, list(row.values())[3:])) == (
            len(records), negative, total, nf, len(distinct), len(first),
            *[hist[h] for h in range(6, 30)]), 'first warning')
        chk += 1
    demand(chk == 6*n_models, 'alarm coverage')
    return chk


def audit(args):
    n, m = 0, 0
    for start, ref in [(1993, [821, 1810]), (2022, [824, 1504])]:
        allrows, counts = [], Counter()
        for y in range(start, start+4):
            rows, events, checks = year_data(args, y)
            allrows += rows
            counts.update(dict(enumerate(events)))
            n += checks
        print(start, 'verified entries, presence, later entries', counts)
        demand([counts[i] for i in [0, 1]] == ref, 'original event totals')
        m += check_alerts(args, '%s-%s' % (start, str(start+3)[-2:]), allrows)
    print('Passed', n, 'blocked loss sums and', m, 'alarm comparisons.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for key in ['cache', 'fits', 'out']:
        ap.add_argument(key, type=Path)
    audit(ap.parse_args())
