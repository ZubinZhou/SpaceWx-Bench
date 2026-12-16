"""Check a decision exported from the offline page. No network access."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
PAGE = 'e9af4cdcd23beb412325d2b7949734834744bed6a919cb86936091f5e80393eb'


def need(flag, what):
    if not flag:
        raise ValueError(what)


def inspect(page, entry, output=None):
    raw = page.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == PAGE, 'offline file changed')
    data = json.loads(raw.split(b'id="values">', 1)[1].split(b'</script>', 1)[0])
    name = entry['scenario']
    need(name in data['tasks'], 'scenario')
    den, curve = data['tasks'][name]
    cap = entry['maximum_missing']
    need(type(cap) is int, 'cap')
    matches = [r for r in curve if r[0] == cap]
    need(len(matches) == 1, 'unknown cap')
    row, = matches
    task = name.split('.')[0]
    ids = data['ids']['.'.join(name.split('.')[:3])]
    cost = entry['strict_threshold']
    need(isinstance(cost, str) and re.fullmatch(r'(?:[0-9]{1,12}(?:\.[0-9]{0,12})?|\.[0-9]{1,12})', cost),
         'expected nonnegative decimal')
    value = Fraction(int(row[3]), int(den))
    need(type(entry['pass']) is bool and (value > Fraction(cost)) == entry['pass'], 'decision')
    need(entry['unit'] == ('Brier reduction × 1,000' if task == 'Kp' else 'MAE saved · sfu'), 'unit')
    need(entry['exact_numerator'] == row[3] and entry['denominator'] == den and
         entry['bound_numerators'] == row[11:13], 'score or bounds')
    files = [ids[i] for i in row[4]]
    need(type(entry['total_reports']) is int and entry['total_reports'] == len(ids) and
         entry['worst_case'] == files and len(set(files)) == len(files) <= cap, 'reports')
    if output is not None:
        sys.path.insert(0, str(HERE.parent/'linked'))
        from boundary import panels
        from shared import solve
        for key, program, denominator, _, _ in panels(output/'data', output):
            if '.'.join(key) != name:
                continue
            need(list(program.reports) == ids, 'source report order')
            score = program.value(tuple(row[4]))
            best, _ = solve(program, [cap], False)[cap]
            need(score == best == int(row[3]) and denominator == int(den), 'replay')
            break
        else:
            raise ValueError('source panel')
    return dict(scenario=name, files=len(files), cap=cap, minimum=str(value),
                threshold=cost, passes=entry['pass'], solved_again=output is not None)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('receipt', type=Path)
    p.add_argument('--page', type=Path, default=HERE.parents[1]/'paper/Outages.html')
    p.add_argument('--replay', type=Path, help='the output directory of linked/run.py')
    args = p.parse_args()
    print(json.dumps(inspect(args.page, json.loads(args.receipt.read_bytes()),
                             args.replay.resolve() if args.replay else None), indent=2))
