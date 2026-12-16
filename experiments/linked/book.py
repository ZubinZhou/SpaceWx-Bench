"""Small-file interface. Seal ordered services before giving the scorer target values."""
import argparse
import hashlib
import itertools
import json
import math
import re
from collections import defaultdict
from datetime import datetime
from fractions import Fraction
from pathlib import Path
from shared import need, Problem, combine, solve, ids
from certify import decide


def decode(content):
    def unique(x):
        need(len(x) == len(dict(x)), 'duplicate JSON key')
        return dict(x)
    return json.loads(content, object_pairs_hook=unique)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def utc(t):
    s = '%Y-%m-%dT%H:%M:%SZ'
    need(type(t) is str and datetime.strptime(t, s).strftime(s) == t, 'UTC timestamp')
    return t


def number(x):
    need(type(x) in (str, int) and re.fullmatch(r'-?\d{1,12}(\.\d{1,12})?', str(x)), 'use decimal strings')
    return Fraction(x)


def tag(s):
    need(type(s) is str and bool(s.strip()) and s.strip() == s, 'identifier')
    return s


def validate(b):
    need(set(b) == {'score', 'clock', 'weights', 'reports', 'calendar'}, 'manifest schema')
    need(b['score'] in ('brier', 'mae'), 'score')
    tag(b['clock'])
    weights = b['weights']
    need(isinstance(weights, dict) and weights and
         all(tag(k) and type(w) is int and w > 0 for k, w in weights.items()), 'positive series weights')
    need(type(b['calendar']) is list and type(b['reports']) is list, 'schedule')
    pool = {}
    for r in b['reports']:
        need(set(r) == {'id', 'issued', 'available'}, 'report schema')
        k = tag(r['id'])
        need(k not in pool and utc(r['issued']) <= utc(r['available']), 'ID or release')
        pool[k] = r['issued'], r['available']
    roster = tuple(sorted(pool, key=lambda k: (pool[k], k)))
    keys, seen, covered = set(), set(), set()
    for u in b['calendar']:
        need(set(u) == {'series', 'issue', 'target', 'options'}, 'schedule schema')
        k = (tag(u['series']), utc(u['issue']), utc(u['target']))
        need(k not in keys and k[1] < k[2], 'duplicate decision or horizon')
        keys.add(k)
        covered.add(k[0])
        seen_sets = []
        opts = u['options']
        need(type(opts) is list and opts, 'missing fallback')
        used = set()
        for i, opt in enumerate(opts):
            need(set(opt) == {'needs', 'candidate', 'reference'}, 'forecast schema')
            req = opt['needs']
            need(type(req) is list and len(set(req)) == len(req) and
                 bool(req) == (i+1 < len(opts)), 'required IDs or terminal')
            need(all(s in pool and pool[s][1] <= k[1] for s in req), 'future or unregistered report')
            need(not any(set(req).issuperset(g) for g in seen_sets), 'unreachable option')
            seen_sets.append(set(req))
            seen.update(req)
            used.update(req)
            for field in ['reference', 'candidate']:
                val = number(opt[field])
                need(b['score'] != 'brier' or 0 <= val <= 1, 'probability')
        need(len(used) <= 12, 'small-file API allows twelve IDs per decision')
    need(covered == set(weights) and seen == set(pool), 'series or report universe')
    return roster


def seal(source):
    manifest = decode(source)
    validate(manifest)
    return (json.dumps({'book': manifest, 'source_sha256': digest(source)},
               sort_keys=True, ensure_ascii=True, separators=(',', ':'))+'\n').encode('ascii')


def evaluate(u, truth, metric, lost):
    # Every test of an ID, including a backup or a co-input, sees this same set.
    for opt in u['options']:
        if lost.isdisjoint(opt['needs']):
            def loss(value):
                d = number(value)-truth
                return d*d if metric == 'brier' else abs(d)
            return loss(opt['reference'])-loss(opt['candidate'])
    raise ValueError('terminal absent')


def compile_book(b, truth):
    roster = validate(b)
    index = {t: i for i, t in enumerate(roster)}
    need(isinstance(truth, dict) and set(truth) == {x['target'] for x in b['calendar']}, 'truth coverage')
    count = defaultdict(int)
    terms = defaultdict(lambda: defaultdict(Fraction))
    nominal = defaultdict(Fraction)
    for u in b['calendar']:
        s = u['series']
        count[s] += 1
        target = number(truth[u['target']])
        need(b['score'] != 'brier' or target in [0, 1], 'binary label')
        keys = sorted(set().union(*(a['needs'] for a in u['options'])))
        gain = evaluate(u, target, b['score'], set())
        nominal[s] += gain
        # Local subset transform. Enumerate only the IDs of this one decision.
        table = [gain-evaluate(u, target, b['score'],
                 {key for j, key in enumerate(keys) if mask >> j & 1}) for mask in range(1 << len(keys))]
        for i in range(len(keys)):
            for mask in range(len(table)):
                if mask >> i & 1:
                    table[mask] -= table[mask ^ (1 << i)]
        for mask, value in enumerate(table):
            if value:
                group = tuple(sorted(index[key] for j, key in enumerate(keys) if mask >> j & 1))
                terms[s][group] += value
    weights = b['weights']
    fractions = [{(): nominal[s]/count[s], **{t: c/count[s] for t, c in terms[s].items()}}
                 for s in weights]
    unit = math.lcm(*(x.denominator for group in fractions for x in group.values()))
    parts = [Problem(roster, int(group[()]*unit), {k: int(v*unit) for k, v in group.items() if k})
             for group in fractions]
    return parts, list(weights.values()), unit*sum(weights.values())


def assess(issued, pin, targets, k, threshold='0', lost=(), fast=False):
    need(digest(issued) == pin, 'issuance hash')
    b = decode(issued)['book']
    truth = decode(targets)
    parts, weights, denominator = compile_book(b, truth)
    p = combine(parts, weights)
    index = {t: i for i, t in enumerate(p.reports)}
    need(all(t in index for t in lost), 'unknown ID')
    selected = ids((index[x] for x in lost), p.n)
    need(type(k) is int and len(selected) <= k <= p.n, 'mask over budget')
    target = math.floor(number(threshold)*denominator)
    ans = decide(p, [(k, target)])[k, target]
    def show(ix):
        return [p.reports[i] for i in ix]
    def direct(ix):
        dropped = set(show(ix))
        gain = defaultdict(list)
        for u in b['calendar']:
            gain[u['series']].append(evaluate(u, number(truth[u['target']]), b['score'], dropped))
        value = sum(w*sum(gain[s])/len(gain[s]) for s, w in b['weights'].items())/sum(weights)
        need(value == Fraction(p.value(ix), denominator), 'direct replay')
        return str(value)
    report = dict(reports=p.n, decisions=len(b['calendar']), nominal=direct(()),
                  supplied=direct(selected), low=str(Fraction(ans.low, denominator)),
                  high=direct(ans.lost), high_mask=show(ans.lost), stage=ans.stage, passed=ans.accepted)
    if not fast:
        exact, mask = solve(p, [k])[k]
        additive, _ = p.approximation(k)
        independent = sum(w*solve(q, [k], False)[k][0] for w, q in zip(weights, parts))
        need(independent <= exact <= p.gain and ans.accepted == (exact > target), 'optimizer disagreement')
        report.update(worst=direct(mask), worst_mask=show(mask),
                      independent=str(Fraction(independent, denominator)),
                      additive=str(Fraction(additive, denominator)))
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest='cmd', required=True)
    a = commands.add_parser('seal')
    a.add_argument('source', type=Path)
    a.add_argument('issued', type=Path)
    b = commands.add_parser('score')
    b.add_argument('issued', type=Path)
    b.add_argument('sha256')
    b.add_argument('labels', type=Path)
    b.add_argument('-k', type=int, required=True)
    b.add_argument('--threshold', default='0')
    b.add_argument('--lost', action='append', default=[])
    b.add_argument('--fast', action='store_true')
    args = ap.parse_args()
    if args.cmd == 'seal':
        data = seal(args.source.read_bytes())
        args.issued.open('xb').write(data)
        print(digest(data))
    else:
        print(json.dumps(assess(args.issued.read_bytes(), args.sha256, args.labels.read_bytes(),
                         args.k, args.threshold, args.lost, args.fast), indent=2))


if __name__ == '__main__':
    main()
