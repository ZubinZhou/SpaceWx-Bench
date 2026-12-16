"""Predict one Kp probability from one eligible bulletin or the empty-bulletin row."""
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from datetime import datetime
from collections import defaultdict
from feeds import (rows, table, digest, inventory, eligible, install, need, save, load, CLOCKS,
                   HOURS, PANELS, HERE, SCALE, kp, ledger)
from grid import measures
from shared import combine, solve

FIELDS = ('slot_utc', 'printed_utc', 'evidence_utc', 'kp_thirds')


def module(source):
    spec = importlib.util.spec_from_file_location("entrant", source)
    plugin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plugin)
    return plugin


def finite(z):
    value = float(z)
    need(math.isfinite(value) and 0 <= value <= 1, 'invalid probability')
    return value


def predict(source, data, out):
    # The callback contract is for trusted local code. It is not a security sandbox.
    pin = digest(source)
    test = out/'entrant'
    test.mkdir(exist_ok=False, parents=True)
    sys.path.insert(0, str(data/'experiments/replication'))
    import task
    stream = inventory(data/'experiments/kp')
    receipt = {}
    total = 0
    for clock in CLOCKS:
        for lead in HOURS:
            v = out/'views'/clock/str(lead)
            code = module(source)
            state = code.fit(rows(v/'train.csv'))
            submissions = []
            last = ''
            for r in rows(v/'test.csv'):
                need(tuple(r) == task.PUBLIC and r['clock'] == clock and int(r['lead']) == lead
                     and r['issue_utc'] > last and r['issue_utc'] >= task.CUT, 'wrong view')
                last = r['issue_utc']
                pool = eligible(stream, r)
                scores = []
                base = dict(r)
                base.update({k: '' for k in FIELDS})
                empty = finite(code.predict(dict(base), state))
                for slot, when, evidence, value, name in pool:
                    query = base | dict(zip(FIELDS, (slot, when, evidence, value)))
                    scores.append([name, slot, finite(code.predict(query, state))])
                submissions.append(dict(issue=last, target=r['target_utc'], matched=empty, cal=empty,
                                        options=scores))
            k = f'{clock}-{lead}.json'
            save(test/k, submissions)
            receipt[k] = digest(test/k)
            total += len(submissions)
    need(total == 43416 and pin == digest(source), 'roster or plugin')
    from feeds import ZIP
    save(test/'seal.json', dict(input_zip=ZIP, plugin=pin, issued=total, files=receipt))
    return digest(test/'seal.json')


def grade(out, signature):
    test = out/'entrant'
    need(digest(test/'seal.json') == signature, 'submission changed')
    board = ledger(out/'data', test)
    # Compare with the issued calendars. This path scores a trusted entrant's predictions.
    result, stresses = [], []
    for (year, clock, h), group in sorted(board.items()):
        records = [v for v in rows(out/'views'/clock/str(h)/'test.csv') if v['issue_utc'][:4] == year]
        need(len(records) == len(group) and all(x['issue_utc'] == y['issue'] and
                 x['target_utc'] == y['target'] and bool(x['kp_thirds']) == bool(y['options'])
                 for x, y in zip(records, group)), 'calendar drift')
        b, q, available = [], [], 0
        for g in group:
            v = g['options'][0][2] if g['options'] else g['cal']
            available += bool(g['options'])
            b.append((g['truth']-finite(g['matched']))**2)
            q.append((g['truth']-finite(v))**2)
        ref, candidate = (1000*math.fsum(seq)/len(seq) for seq in (b, q))
        result.append(dict(year=year, clock=clock, lead=h, n=len(group), available=available,
                           baseline=f'{ref:.8f}', candidate=f'{candidate:.8f}', gain=f'{ref-candidate:.8f}'))
    for y in PANELS:
        for clock in CLOCKS:
            for policy in ('direct', 'chain'):
                parts, n = kp([board[y, clock, h] for h in (24, 48)], policy, 'matched')
                w, den = measures('Kp', n, (1, 1))
                p = combine(parts, w)
                caps = [p.n*r//100 for r in [0, 1, 5, 10]]
                for k, (val, lost) in solve(p, caps).items():
                    stresses.append(dict(year=y, clock=clock, policy=policy, k=k, reports=p.n,
                        reduction=f'{val/den:.9f}', witness='|'.join(p.reports[i] for i in lost)))
    need(len(result) == 18 and len(stresses) == 48, 'panels')
    table(test/'report.csv', result)
    table(test/'stress.csv', stresses)
    print('Scored', sum(t['n'] for t in result), 'decisions, 18 complete calendars and 48 outage minima.')


def check(out):
    folder = out/'entrant'
    gold = {(x['year'], x['clock'], x['lead']): x for x in rows(out/'fusion.csv') if x['scope'] == 'complete'}
    result = list(rows(folder/'report.csv'))
    need(len(result) == len(gold), 'entrant coverage')
    for row in result:
        reference = gold[row['year'], row['clock'], row['lead']]
        need(row['baseline'] == reference['native'] and row['candidate'] == reference['tuned']
             and row['n'] == reference['n'] and row['available'] == reference['available'], 'example mismatch')
    captured = (folder/'seal.json').read_bytes()
    try:
        grade(out, '0'*64)
    except ValueError as error:
        need(str(error) == 'submission changed', 'wrong rejection')
    else:
        raise AssertionError('ignored pin')
    need((folder/'seal.json').read_bytes() == captured, 'unexpected change')
    print('The independent example matches all native and training-weighted point scores.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest='action', required=True)
    a = commands.add_parser('issue')
    a.add_argument('zip', type=Path)
    a.add_argument('source', type=Path)
    a.add_argument('out', type=Path)
    b = commands.add_parser('grade')
    b.add_argument('out', type=Path)
    b.add_argument('pin')
    args = ap.parse_args()
    if args.action == 'issue':
        args.out.mkdir(exist_ok=False, parents=True)
        data = args.out/'data'
        install(args.zip, data)
        sys.path.insert(0, str(data/'experiments/replication'))
        import task
        task.build(data/'reference', args.out/'views')
        print(predict(args.source, data, args.out))
    else:
        grade(args.out, args.pin)
