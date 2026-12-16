"""Offline audit. Use a new output directory. No network or accelerators required."""
from pathlib import Path
import argparse
import csv
import hashlib
import os
import sys
import time

for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[var] = '1'
sys.dont_write_bytecode = True
import numpy as np
from feeds import HERE, issue, install, digest, need
from quick import default_zip
import claims
import boundary
import exhaust
import fusion
import grid
import participant
import state
import storm
import pooled
import controls
import verify_controls
import verify_fusion
import verify_outages
import verify_state


def exports(out):
    files = sorted(out.glob('*.csv'))+[out/'masks.json', out/'failure_masks.json',
                 out/'entrant/report.csv', out/'entrant/stress.csv']
    need(len(files) == 30, 'output inventory')
    return {p.relative_to(out).as_posix(): digest(p) for p in files}


def compare(out):
    records = exports(out)
    gold = {f.relative_to(HERE/'results').as_posix(): f for f in (HERE/'results').rglob('*') if f.is_file()}
    if not gold:
        print('Reference tables absent. Internal audits only.')
        return
    need(gold.keys() == records.keys(), 'published inventory')
    for k, v in records.items():
        need(v == digest(gold[k]), 'reference differs '+k)
    print('All', len(records), 'published outputs match.')


def replay(out, archive):
    need(__debug__, 'do not run with -O')
    need(sys.version_info[:2] == (3, 11) and np.__version__ == '2.2.6', 'see requirements.txt')
    out.mkdir(exist_ok=False, parents=True)
    start = time.monotonic()
    def step(label):
        print('[%6.1fs]' % (time.monotonic()-start), label, flush=True)
    source = out/'data'
    install(archive, source)
    step('authenticated the input kit')
    exhaust.check()
    storm.negative_tests()
    step('schedules and model submissions')
    issue(source, out)
    participant_pin = participant.predict(HERE/'example/participant.py', source, out)
    step('scoring sealed forecasts')
    participant.grade(out, participant_pin)
    fusion.fusion(source, out)
    participant.check(out)
    verify_fusion.audit(out)
    step('shared decisions')
    grid.evaluate(source, out)
    boundary.run(out)
    step('independent chronological reversal and raw replay')
    verify_outages.audit(out)
    step('D2 state comparisons')
    state.run(HERE/'data', out)
    verify_state.verify(HERE/'data', out)
    controls.compute(HERE/'route', out)
    verify_controls.audit(HERE/'data', HERE/'route', out)
    pooled.pool(HERE/'route', out)
    pooled.independent(HERE/'route', out)
    compare(out)
    claims.check(out)
    with (out/'CHECKSUMS').open('x', encoding='utf8', newline='') as f:
        for k, v in sorted(exports(out).items()):
            f.write(v+'  '+k+'\n')
    step('verified '+digest(out/'CHECKSUMS'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--archive', type=Path, default=default_zip())
    args = ap.parse_args()
    replay(args.out.resolve(), args.archive)
