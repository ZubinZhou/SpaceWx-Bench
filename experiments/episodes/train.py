"""Train a single matched seed across the three views and both readouts."""
from heads import neural
from storm import SEEDS, YEARS, sha, fold, encode, ROOT, array_id, negative_tests
from route_fit import expose
from fit import write
import argparse, json, time
from pathlib import Path
import numpy as np


def inputs(raw, view, mu, sd):
    return expose(raw, mu, sd) if view == 'L' else encode(raw, view, mu, sd)


def main(a):
    if not __debug__:
        raise RuntimeError('Assertions required')
    negative_tests()
    run = {k: neural(a.device, a.bus, k) for k in 'AN'}
    a.out.mkdir(parents=True, exist_ok=True)
    identity = {k: sha(ROOT/k) for k in ['storm.py', 'route_fit.py', 'heads.py',
                'train.py', 'fit.py', 'years.json', 'clocks.json', 'DESIGN.md']}
    for year in YEARS:
        raw, y, test = fold(a.cache, year)
        mu, sd = np.nanmean(raw,(0,1)), np.nanstd(raw,(0,1))
        y[:, :2] = (y[:, :2]-y[:, :2].mean(0))/y[:, :2].std(0)
        prev = None
        for view in 'SLH':
            tr, tx = (inputs(q, view, mu, sd) for q in (raw, test))
            for kind in 'AN':
                key = a.out/f'{year}_{kind}_{view}_{a.seed}'
                ck, note = key.with_suffix('.npz'), key.with_suffix('.json')
                if not note.exists():
                    t0 = time.monotonic()
                    pred, state, z = run[kind](tr,y,tx,a.seed)
                    assert z['steps']==384 and z['parameters']==20105
                    assert pred.shape==(len(test),3) and ((0<=pred)&(pred<=1)).all()
                    write(ck,dict(p=pred,**state))
                    z.update(year=year,kind=kind,view=view,seed=a.seed,code=identity,
                             train=len(y),test=len(test),predictions=array_id(pred),bundle=sha(ck),
                             mu=mu.tolist(),sd=sd.tolist(),elapsed=time.monotonic()-t0)
                    with note.open('x') as stream:
                        stream.write(json.dumps(z,sort_keys=True,allow_nan=False)+'\n')
                z=json.loads(note.read_bytes())
                assert z['code']==identity and sha(ck)==z['bundle']
                pair=z['initial'],z['orders']
                if prev is not None:
                    assert prev==pair
                prev=pair
                print(key.name,z['steps'],z['predictions'],round(z['elapsed'],2),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for k in ['cache','out']:
        ap.add_argument(k,type=Path)
    ap.add_argument('seed',type=int,choices=SEEDS)
    ap.add_argument('--device',default='cpu',choices=['cpu','cuda'])
    ap.add_argument('--bus')
    main(ap.parse_args())
