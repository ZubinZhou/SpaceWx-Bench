"""Audit by direct candidate enumeration and a reverse DP on unrounded losses.
No polynomial coefficients, primary code paths or weights from the solver.
"""
import csv
import json
import sys
import math
import io
import zipfile
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timedelta

import numpy as np


def read(path):
    return json.loads(path.read_bytes())


def records(path):
    with path.open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def candidates(folder):
    pool = defaultdict(list)
    for name in ('data', 'data-2026'):
        for r in records(folder/name/'updates.csv'):
            if r['kp_thirds']:
                pool[0, r['target_utc']].append((r['file'], (r['scheduled_utc'], r['issued_utc'],
                                                             r['modified_utc'], r['kp_thirds'])))
    for r in records(folder/'wire.csv'):
        if r['state'] == 'chosen':
            for key, val in r.items():
                if not key.startswith('day') or not val:
                    continue
                dt = datetime.fromisoformat(r['scheduled_utc'][:10])
                dt += timedelta(days=int(key[3]), hours=int(key[-2:]))
                target = dt.strftime('%Y-%m-%dT%H:%M:%SZ')
                pool[1, target].append((r['member'], (r['scheduled_utc'], r['issued_utc'],
                                                       r['wmo_utc'], val)))
    return pool


def rebuild(folder):
    sys.path.insert(0, str(folder/'experiments/replication'))
    import task
    import example
    spec = {(p['clock'], str(p['lead'])): p['models'] for p in
            read(folder/'reference/forecasts/exceedance/seal.json')['parameters']}
    native = task.histories(folder/'reference')
    truth = task.truth(False)
    pool = candidates(folder/'experiments/kp')
    dates = defaultdict(dict)
    groups = defaultdict(list)
    for item in task.roster():
        now, target, lead, mode = task.key(item)
        if lead == '72':
            continue
        yr = now[:4]
        models = spec[mode, lead]
        x = native[now, lead]
        options = pool[mode == 'wmo', target]
        ranks = []
        for name, fields in options:
            slot, printed, evidence, val = task.latest([fields], now, mode, False)
            if not val:
                continue
            p = float(x['native'])
            params = models['matched']
            q = min(1-1e-6, max(1e-6, p))
            z = params['intercept'] + params['coef'][0]*math.log(q/(1-q))
            ref = 1/(1+math.exp(-z))
            baseline = example.predict(dict(native=p, kp_thirds=''), models)
            forecast = example.predict(dict(native=p, kp_thirds=val), models)
            y = truth[target]
            gain = [(v-y)**2-(forecast-y)**2 for v in (ref, baseline)]
            dates[yr, mode][name] = slot
            ranks.append(((slot, printed, evidence, val), name, gain))
        ranks.sort(reverse=True)
        assert len({a[0] for a in ranks}) == len(ranks)
        groups[yr, mode, int(lead)].append([(k, g) for _, k, g in ranks])
    return groups, dates


def local_costs(group, index, back, ref):
    """Each use is charged at its oldest eligible file. Bits represent missing files."""
    n = len(index)
    cost = np.zeros((n, 16))
    nominal = 0.
    single = np.zeros(n)
    uses = []
    for options in group:
        if not options:
            continue
        vals = [(index[nm], g[ref]*(1000/len(group))) for nm, g in
                (options if back else options[:1])]
        first = min(a for a, _ in vals)
        assert max(a for a, _ in vals) <= first+3
        for state in range(16):
            for pos, g in vals:
                if not state & (1 << (pos-first)):
                    cost[first, state] += g
                    break
        nominal += vals[0][1]
        single[vals[0][0]] += vals[0][1]-(vals[1][1] if len(vals) > 1 else 0)
        uses.append(vals)
    return cost, nominal, single, uses


def reverse(local, limit):
    # Iterate from latest to earliest, retaining the next 3 decisions.
    dp = np.full((8, limit+1), np.inf)
    dp[0, 0] = 0
    for row in local[::-1]:
        update = np.empty_like(dp)
        update[::2] = (dp + row[::2, None]).reshape(2, 4, -1).min(0)
        update[1::2, 0] = np.inf
        update[1::2, 1:] = (dp[:, :-1] + row[1::2, None]).reshape(2, 4, -1).min(0)
        dp = update
    return np.minimum.accumulate(dp.min(0))


def actual(uses, mask):
    return math.fsum(next((v for i, v in row if i not in mask), 0.) for row in uses)


def check_kp(folder, table, paths):
    groups, dates = rebuild(folder)
    raw = folder.parent/'frontier.csv'
    curve, least = {}, {}
    if raw.is_file():
        curve = {tuple(list(x.values())[:6])+(int(x['k']),): x for x in records(raw)}
        least = {tuple(list(x.values())[:6])+(int(round(float(x['cost'])*100)),): x
                 for x in records(folder.parent/'first_failure.csv')}
        loss_sets = read(folder.parent/'failure_masks.json')
        assert len(curve) == 4344 and len(least) == len(loss_sets) == 216
    errors = []
    for (year, mode), book in sorted(dates.items()):
        index = {name: i for i, name in enumerate(sorted(book, key=lambda k: (book[k], k)))}
        n = len(index)
        for route in ('direct', 'chain'):
            for ref, name in enumerate(('matched', 'constant')):
                fields = [local_costs(groups[year, mode, lead], index, route == 'chain', ref)
                          for lead in (24, 48)]
                axis = [reverse(t[0], n//10) for t in fields]
                for u, v in ((1, 1), (3, 1), (1, 3)):
                    def mix(z):
                        return (u*z[0]+v*z[1])/(u+v)
                    optimum = reverse(mix([f[0] for f in fields]), n//10)
                    split = mix(axis)
                    full = mix([f[1] for f in fields])
                    order = np.sort(mix([f[2] for f in fields]))[::-1]
                    if curve:
                        table4 = mix([f[0] for f in fields])
                        z = table4.copy()
                        for bit in (1, 2, 4, 8):
                            for item in range(16):
                                if item & bit:
                                    z[:, item] -= z[:, item ^ bit]
                        truncated = []
                        for degree in (2, 3):
                            game = np.zeros_like(table4)
                            for each in range(16):
                                if each.bit_count() <= degree:
                                    for m in range(16):
                                        if m & each == each:
                                            game[:, m] += z[:, each]
                            truncated.append(reverse(game, n//10))
                        label = ('Kp', year, mode, route, name, f'{u}{v}')
                        methods = dict(separate=split, additive=full-np.r_[0., np.maximum(
                            order[:n//10], 0.).cumsum()], pair=truncated[0], triple=truncated[1], exact=optimum)
                        for i in range(n//10+1):
                            row = curve[label+(i,)]
                            for field, series in methods.items():
                                assert abs(int(row[field])/int(row['denominator'])-series[i]) < 2e-7
                        for c in (0, 25, 50):
                            start = least[label+(c,)]
                            for field, series in methods.items():
                                critical = next((str(i) for i, score in enumerate(series)
                                                 if score <= c/100), '')
                                assert critical == start[field], (label, c, field)
                            fail = loss_sets['.'.join(label+(str(c),))]
                            if fail is not None:
                                ix = {index[key] for key in fail}
                                worst = mix([actual(z[3], ix) for z in fields])
                                assert len(ix) == len(fail) == int(start['exact'])
                                assert worst <= c/100 and abs(worst-optimum[len(ix)]) < 1.1e-8
                            else:
                                assert not start['exact']
                    for pct in (0, 1, 5, 10):
                        k = pct*n//100
                        key = f'Kp.{year}.{mode}.{route}.{name}.{u}{v}.{pct}'
                        row = table[key]
                        assert int(row['k']) == k and int(row['reports']) == n
                        mask = {index[x] for x in paths[key]}
                        assert len(mask) == len(paths[key]) <= k
                        direct = mix([actual(z[3], mask) for z in fields])
                        assert abs(direct-optimum[k]) < 1.1e-8
                        approx = full-np.maximum(order[:k], 0.).sum()
                        for what, x in (('exact', optimum[k]), ('exact', direct),
                                        ('nominal', full), ('separate', split[k]),
                                        ('additive', approx)):
                            stored = int(row[what])/int(row['denominator'])
                            errors.append(abs(x-stored))
                            assert all((x > c) == (stored > c) for c in (0., .25, .5))
    assert len(errors) == 288*5 and max(errors) < 1.e-7
    return max(errors)


def solar(folder, table, masks):
    # Also use the independently written reverse algorithm from the input kit.
    sys.path.insert(0, str(folder/'experiments/decisions'))
    import audit_solar
    audit_solar.audit(folder/'experiments/decisions/results')
    raw = folder/'horizon/SpaceWx-Bench-Records.zip'
    with zipfile.ZipFile(raw) as z, zipfile.ZipFile(io.BytesIO(z.read('inputs.zip'))) as source:
        def csvread(k):
            return list(csv.DictReader(io.StringIO(source.read(k+'.csv').decode())))
        byday = {r['day']: 2*int(r['flux']) for r in csvread('target') if r['flux']}
        checked = 0
        for panel in ('N96', 'N15', 'N24', 'B01', 'B13'):
            data = csvread(panel+'-base')
            ids = {}
            good = defaultdict(int)
            for r in data:
                if r['active'] != '1':
                    continue
                d = r['day']
                assert ids.setdefault(d, r['forecast']) == r['forecast']
                if r['history']:
                    prev = str(datetime.fromisoformat(d).date()-timedelta(days=int(r['step'])))
                    assert ids.setdefault(prev, r['history']) == r['history']
                good[d] += int(r['target'] in byday)
            assert len(ids) == len(set(ids.values()))
            for key in paths_for_panel(masks, panel):
                row = table[key]
                missing = {ids[d] for d in masks[key]}
                assert len(missing) == len(masks[key]) <= int(row['k'])
                score = 0
                for r in data:
                    if (r['active'] == '0' or r['target'] not in byday
                            or r['forecast'] in missing
                            or (row['scope'] == 'triples' and good[r['day']] != 3)):
                        continue
                    x, raw = int(r['x']), int(r['raw'])
                    y = byday[r['target']]
                    use = r['history'] and (row['policy'] == 'next' or r['history'] not in missing)
                    sign = (x-2*int(r['prior']))*(raw-x) if use else 0
                    pred = raw if sign > 0 else x if sign < 0 else (x+raw)//2
                    score += int(row['weights'][int(r['step'])-1])*(abs(x-y)-abs(pred-y))
                assert score == int(row['exact']), key
                checked += 1
    assert checked == 480
    return checked


def paths_for_panel(masks, panel):
    return (k for k in masks if k.startswith('D6.'+panel+'.'))


def audit(out):
    assert __debug__
    table = {'.'.join(list(r.values())[:7]): r for r in records(out/'minima.csv')}
    masks = read(out/'masks.json')
    assert len(masks) == 768 and set(table) == set(masks)
    err = check_kp(out/'data', table, masks)
    n = solar(out/'data', table, masks)
    print('Passed 288 Kp raw optimizations and witnesses, discrepancy', err,
          'and D6 witnesses', n, flush=True)
    return err


if __name__ == '__main__':
    audit(Path(sys.argv[1]).resolve())
