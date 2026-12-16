"""Wall time and peak allocations for nonlinear decision groups, excluding input compilation."""
import argparse
import gc
import platform
from pathlib import Path
import tracemalloc
from statistics import median
from time import perf_counter_ns
import numpy as np
from boundary import panels, queries, DIMS
from shared import need, solve
from certify import decide
from feeds import rows, save


def bench(out, repeats, file):
    keys = (*DIMS, 'weights')
    jobs = {'Kp': [], 'D6': []}
    values = {tuple(r[k] for k in keys)+(int(r['k']),): int(r['exact'])
              for r in rows(out/'minima.csv')}
    for key, p, den, _, _ in panels(out/'data', out, nonlinear=True):
        which = key[0]
        calls = [(k, h) for k, h, _, _ in queries(p, den, which == 'Kp')]
        chain = [values[key+(k,)] > h for k, h in calls]
        jobs[which].append((p, calls, chain))
    def execute(records, mode):
        for p, calls, gold in records:
            if mode == 'exact':
                result = solve(p, [k for k, h in calls], trace=False)
                actual = [result[k][0] > h for k, h in calls]
            else:
                result = decide(p, calls, refine=mode == 'two_stage', trace=False)
                actual = [result[k, h].accepted for k, h in calls]
            need(actual == gold, 'speed/accuracy mismatch')
    report = dict(os=platform.system(), python=platform.python_version(), numpy=np.__version__,
                  reference='nonlinear, nonendpoint, one batch per panel and weights, no exact traces',
                  timing='seconds by perf_counter_ns. Excludes input and compilation. Rotated after one warmup.',
                  memory='tracemalloc peak incremental bytes, separate untimed pass, input precompiled.',
                  repeats=repeats, tasks={})
    for task, records in jobs.items():
        modes = ['exact', 'uniform', 'two_stage']
        total = sum(len(calls) for _, calls, _ in records)
        need((len(records), total) == ((36, 324) if task == 'Kp' else (40, 480)), 'batch count')
        sub = dict(batches=len(records), decisions=total, measurements={})
        timing = {k: [] for k in modes}
        for i in range(-1, repeats):
            for j in range(len(modes)):
                mode = modes[(j+i+1)%len(modes)]
                gc.collect()
                t = perf_counter_ns()
                execute(records, mode)
                elapsed = (perf_counter_ns()-t)/1e9
                if i >= 0:
                    timing[mode].append(elapsed)
            print(task, 'round', i, [round(timing[k][-1], 3) for k in modes] if i >= 0 else 'warmup', flush=True)
        for k in modes:
            gc.collect()
            tracemalloc.start()
            execute(records, k)
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            sub['measurements'][k] = dict(times=timing[k], median=median(timing[k]), peak=peak,
                speedup=median(timing['exact'])/median(timing[k]))
        report['tasks'][task] = sub
        print(task, {k: (round(t['speedup'], 3), t['peak'])
                     for k, t in sub['measurements'].items()}, flush=True)
    save(file, report)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('file', type=Path)
    ap.add_argument('--repeats', type=int, default=6)
    args = ap.parse_args()
    bench(args.out, args.repeats, args.file)
