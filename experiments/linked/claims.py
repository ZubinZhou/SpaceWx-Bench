"""Check the counts and rounded values carried into the paper, without NumPy."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import csv
import sys

HERE = Path(__file__).resolve().parent


def check(out):
    assert __debug__, 'run without -O'
    def rows(k, folder=out):
        return list(csv.DictReader((folder/(k+'.csv')).read_text('utf8').splitlines()))
    def select(data, **query):
        return [r for r in data if all(r[k] == str(v) for k, v in query.items())]
    def one(data, **query):
        x, = select(data, **query)
        return x
    for item in (HERE/'RESULT-CHECKSUMS').read_text().splitlines():
        expected, key = item.split('  ', 1)
        assert hashlib.sha256((out/key).read_bytes()).hexdigest() == expected
    grid = rows('decisions')
    live = [t for t in grid if t['pct'] not in ('0', '100')]
    assert (len(grid), len(live)) == (2304, 1608)
    def tally(g):
        return [len(g), sum(float(t['exact']) > float(t['cost']) for t in g),
                sum(t['independent_call'] == 'false_reject' for t in g),
                sum(t['additive_call'] == 'false_reject' for t in g),
                sum(t['additive_call'] == 'false_pass' for t in g)]
    radio = select(live, task='D6')
    assert tally(radio) == [960, 240, 27, 4, 0]
    assert tally(select(radio, policy='next')) == [480, 127, 11, 0, 0]
    assert tally(select(radio, policy='never')) == [480, 113, 16, 4, 0]
    assert all(t['independent_call'] != 'false_pass' for t in grid)
    assert all(t['additive_call'] in ['pass', 'reject'] for t in grid if t['policy'] in ['direct', 'next'])
    kp = select(live, task='Kp', policy='chain', reference='matched')
    assert tally(kp) == [162, 24, 14, 0, 46]
    assert tally(select(live, policy='chain', reference='constant')) == [162, 21, 13, 0, 40]
    primary = select(kp, weights='11', cost='0.00')
    assert tally(primary) == [18, 6, 3, 0, 6]
    assert all((float(x['exact']) > 0) == (x['pct'] == '1') for x in primary)
    assert tally(select(live, policy='direct', reference='matched', weights='11', cost='0.00'))[2:] == [3, 0, 0]
    for y, pct, value in [(2025, 5, (-1.386, .307, -1.131)), (2026, 1, (-.044, .353, .250))]:
        row = one(primary, scope='header', period=y, pct=pct)
        assert tuple(round(float(row[k]), 3) for k in ['separate', 'additive', 'exact']) == value
    dates = select(rows('first_failure'), policy='chain', reference='matched')
    assert len(dates) == 54
    assert [sum(r[m] != r['exact'] for r in dates) for m in ['separate','additive','pair','triple']] == [47,44,23,0]
    assert [r['exact'] for r in select(dates, cost='0.00', weights='11')] == list(map(str,[10,8,13,8,6,10]))
    curve = select(rows('frontier'), policy='chain', reference='matched')
    assert len(curve) == 1086
    assert sum(abs(int(t['triple'])-int(t['exact']))/int(t['denominator']) > 1e-7 for t in curve) == 829
    assert sum((int(t['degree2'])*100 > c*int(t['denominator'])) !=
               (int(t['exact'])*100 > c*int(t['denominator'])) for t in
               select(rows('orders'), reference='matched') if t['pct'] != '0' for c in (0, 25, 50)) == 7
    proof = [t for t in rows('screen') if t['pct'] not in ('0', '100') and t['policy'] in ('never','chain')]
    assert Counter(t['stage'] for t in proof) == dict(uniform=745, balanced=38, exact=21)
    assert Counter(t['task'] for t in proof if t['stage'] == 'exact') == {'Kp':7,'D6':14}
    print('Kp, F10.7, separate, additive, pair, triple and certified decision counts passed.')
    for os in ('linux','windows'):
        timing = json.loads((HERE/'timings'/(os+'.json')).read_bytes())['tasks']
        ratios = []
        for k in ('Kp','D6'):
            measures = timing[k]['measurements']
            ref = measures['exact']
            fast = measures['two_stage']
            assert ref['peak'] < fast['peak']
            ratios.append(round(ref['median']/fast['median'], 2))
        assert ratios == ([1.72, 3.80] if os == 'linux' else [1.59, 3.87])
    data = [t for t in rows('fusion') if t['scope'] == 'complete' and t['lead'] != '72']
    assert [sum(float(t[m]) < float(t['native']) for t in data) for m in ('half','fifth','tuned')] == [0,12,8]
    for k, passed in [('native', 0), ('tuned', 1), ('matched', 0)]:
        group = select(rows('fusion_bands'), base=k)
        assert len(group) == 12
        assert sum(float(t['gain']) > 0 for t in group) == (8 if k == 'native' else 12)
        assert sum(min(float(t['lo28']),float(t['lo56'])) > 0 for t in group) == passed
    print('Measured time ratios and Kp frozen baselines passed.')
    records = rows('pooled_bands')
    assert len(records) == 112
    data = rows('route_scores')
    for j, period in enumerate(['1993-96', '2022-25']):
        def value(c, event='presence', m='TCN'):
            return one(records, period=period, comparison=c, event=event, learner=m)
        def low(t):
            return min(float(t[k]) for k in ('lo28','lo56'))
        def crosses(t):
            return all(float(t['lo'+h]) <= 0 <= float(t['hi'+h]) for h in ('28','56'))
        nums = [float(value(k)['gain']) for k in ('SH','SL','LH','SL-LH')]
        assert [round(v,2) for v in nums] == [[10.4,9.21,1.19,8.01],[3.25,2.92,.34,2.58]][j]
        assert round(100*nums[1]/nums[0],1) == [88.5,89.6][j]
        assert low(value('SL-LH')) > 0 and float(value('SL-LH')['delete_min']) > 0
        assert crosses(value('LH')) and crosses(value('SH',m='tree'))
        assert (low(value('LH','entry')) > 0) == (j == 0)
        for ev in ('entry','ahead'):
            assert low(value('WQ',ev)) > 0
        for m in ('tree','TCN'):
            assert crosses(value('SH','ahead',m))
        state = one(data, period=period, event='presence', state='last_active')
        assert (int(state['n']), int(state['positives'])) == [(611,555),(567,500)][j]
        assert int(one(data, period=period, event='entry', state='last_active')['positives']) == 0
        daily, rolling = rows('daily_recall'), rows('first_leads')
        for k in ('S','H'):
            who = 'TCN_'+k
            d = one(daily, period=period, service=who, pct=5)
            r = one(rolling, period=period, service=who, threshold='0.1')
            assert int(d['events']) == [102,103][j] and int(r['events']) == 103
            assert float(d['expected_hits']) == {'S':[9,9], 'H':[11,15]}[k][j]
            assert int(r['hits']) == {'S':[64,67],'H':[70,67]}[k][j]
    print('D2 routing, simultaneous contrast, recent state and onset accounting passed.')


if __name__ == '__main__':
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE/'results')
