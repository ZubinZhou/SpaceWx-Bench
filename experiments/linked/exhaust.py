"""Small-instance certificates, worst-case masks, logical failures, and indistinguishability."""
from copy import deepcopy
from itertools import combinations
import json
import random
from pathlib import Path

from shared import Problem, chain, solve, charges, combine, screen
from certify import decide
from book import seal, digest, assess, decode, compile_book

HERE = Path(__file__).resolve().parent


def reject(f, *args):
    try:
        f(*args)
    except ValueError:
        return
    raise AssertionError('invalid case accepted')


def subsets(n, k):
    for m in range(k+1):
        yield from combinations(range(n), m)


def oracle(p, truth=None):
    values = {x: p.value(x) for x in subsets(p.n, p.n)}
    if truth is not None:
        assert all(v == truth(set(x)) for x, v in values.items())
    cap = range(p.n+1)
    exact = solve(p, cap)
    opposite = solve(p.reverse(), cap, trace=False)
    asks = []
    for k in cap:
        scores = {x: v for x, v in values.items() if len(x) <= k}
        v = min(scores.values())
        assert v == exact[k][0] == opposite[k][0] and scores[exact[k][1]] == v
        asks.extend([(k, v-1), (k, v), (k, v+1), (k, 0)])
        linear = all(p.gain-sum(p.singles()[j] for j in x) == val for x, val in scores.items())
        assert linear == (not any(1 < len(t) <= k for t in p.terms))
        for refine in (False, True):
            load, scale = charges(p, k, refine)
            assert all(sum(load[i] for i in x) >= scale*(p.gain-z) for x, z in scores.items())
            a, b, mask, kind = screen(p, k, refine)
            assert a <= v <= b and scores[mask] == b
    for refine in (False, True):
        decisions = decide(p, asks, refine=refine)
        for key, result in decisions.items():
            k, h = key
            value = exact[k][0]
            assert result.accepted == (value > h)
            assert result.low <= value <= result.high == values[result.lost] and len(result.lost) <= k
    return len(values)


def indistinguishable(k):
    # Multiply Brier gains by four. +1 is (.5^2-0^2)*4, +2 and -2 use .75 vs .25.
    n = k+1
    files = tuple(map(str, range(n)))
    def service(x):
        rows = [((i,), (1,), 0) for i in range(n)]
        rows += [(list(reversed(range(k))), [x]*k, 0), (list(reversed(range(1, n))), [-x]*k, 0)]
        return chain(files, rows)
    a, b = service(0), service(2)
    assert a.gain == b.gain and a.reports == b.reports
    assert all(a.value(mask) == b.value(mask) for mask in subsets(n, k-1))
    assert solve(a, [k])[k][0] == 1 and solve(b, [k])[k][0] == -1
    assert a.approximation(k)[0] == b.approximation(k)[0] == 1
    return oracle(a)+oracle(b)


def example():
    initial = (HERE/'example/forecast.json').read_bytes()
    source = decode(initial)
    labels = (HERE/'example/truth.json').read_bytes()
    issued = seal(initial)
    pin = digest(issued)
    assert pin == 'fb3fc0567444fdb34acd0763b605ba2781ff04ba9ad3925f50ac2bc329af3756'
    args = (issued, pin, labels)
    report = assess(*args, 2, lost=['A', 'B'])
    assert report['additive'] == '1/20' and report['worst'] == report['supplied'] == '-1/20'
    assert not report['passed'] and assess(*args, 1)['passed']
    # The same file A appears twice. It costs one unit. A missing B cannot back up missing A.
    assert assess(*args, 1, lost=['A'])['supplied'] == '1/10'
    reject(assess, *args, 2, '0', ['A', 'A'])
    reject(assess, *args, 1, '0', ['A', 'B'])
    reject(assess, *args, 1, '0', ['unseen'])
    reject(assess, issued+b' ', pin, labels, 1)
    reject(assess, issued, pin, b'{}', 1)
    reject(seal, b'{"reports":[],"reports":[]}')
    for name in ('duplicate', 'future', 'terminal', 'repeat', 'missing', 'bounds', 'label', 'origin', 'late'):
        b = deepcopy(source)
        row = b['calendar'][0]
        if name == 'duplicate':
            b['reports'].append(b['reports'][0])
        if name == 'future':
            b['reports'][2]['available'] = '2001-01-04T00:00:01Z'
        if name == 'terminal':
            row['options'].pop()
        if name == 'repeat':
            row['options'][0]['needs'].append('A')
        if name == 'missing':
            b['reports'].pop()
        if name == 'bounds':
            row['options'][0]['candidate'] = '1.1'
        if name == 'label':
            row['truth'] = 1
        if name == 'origin':
            b['calendar'].append(row)
        if name == 'late':
            row['issue'] = row['target']
        reject(seal, json.dumps(b).encode())
    # A forecast using A and B can fall back to A alone. Losing only B must not drop A.
    b = deepcopy(source)
    b['score'] = 'mae'
    b['calendar'][0]['options'].insert(0, dict(needs=['A', 'B'], reference='5', candidate='2'))
    blob = seal(json.dumps(b).encode())
    for i in range(4):
        for mask in combinations('ABC', i):
            assess(blob, digest(blob), labels, i, lost=mask)
    p = Problem(('a', 'b'), 8, {(0,): 3, (1,): 2, (0, 1): -6})
    assert solve(p, [2])[2][0] == 5
    reject(Problem, ('a', 'a'), 1, {})
    reject(Problem, ('x',), 1, {(0, 0): 1})
    reject(chain, ('a',), [([0, 0], [1, 1], 0)])
    reject(solve, p, [-1])
    reject(solve, p, [3])
    reject(solve, p, [1], True, 1)
    reject(solve, Problem(tuple(map(str, range(18))), 17, {(0, 17): 2}), [3])
    reject(solve, Problem(('x', 'y'), 0, {(0, 1): 2**60}), [2])
    reject(combine, [p, p.reverse()], [1, 1])
    reject(combine, [p], [-1])
    reject(decide, p, [(3, 0)])
    assert not decide(p, [(2, 5)])[2, 5].accepted


def check():
    example()
    masks = sum(indistinguishable(k) for k in range(2, 8))
    rng = random.Random(20261216)
    total = 0
    for n in range(1, 9):
        names = tuple(map(str, range(n)))
        for trial in range(20):
            coeff = {t: rng.randint(-12, 12) for t in subsets(n, min(4, n)) if t and rng.random() < .45}
            a = Problem(names, rng.randint(-9, 20), coeff)
            rows = []
            for _ in range(n+2):
                ix = rng.sample(range(n), rng.randint(0, min(n, 5)))
                values = [rng.randint(-8, 8) for _ in ix]
                rows.append((ix, values, rng.randint(-4, 4)))
            b = chain(names, rows)
            def direct(mask):
                return sum(next((v for i, v in zip(ix, values) if i not in mask), end)
                           for ix, values, end in rows)
            masks += oracle(a)+oracle(b, direct)+oracle(combine([a, b], [2, 3]),
                                                   lambda m: 2*a.value(m)+3*direct(m))
            total += 3
    print('Passed', total, 'random problems plus 12 paired construction instances,',
          masks, 'masks, and input rejection tests.')


if __name__ == '__main__':
    assert __debug__, 'run without -O'
    check()
