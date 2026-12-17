"""Recreate all study tables without network access or D2 source observations."""
from pathlib import Path
import csv, json, math, os, subprocess, sys, hashlib

ROOT=Path(__file__).resolve().parent
LINK=ROOT.parent/'linked'
KIT=ROOT.parents[1]/'kits/SpaceWx-Bench-Decisions.zip'


def call(file,*args):
    env=os.environ.copy()
    env.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
               PYTHONUTF8='1',PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
    subprocess.run([sys.executable,'-Bs',str(ROOT/file),*map(str,args)],check=True,cwd=ROOT,env=env)


def check(a,b):
    if a==b:
        return
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:
            check(a[k],b[k])
    elif isinstance(a,list):
        assert len(a)==len(b)
        for x,y in zip(a,b):
            check(x,y)
    else:
        assert math.isclose(float(a),float(b),rel_tol=0,abs_tol=1e-7),(a,b)


def compare(a,b):
    if a.read_bytes()==b.read_bytes():
        return True
    if a.suffix=='.csv':
        def read(f):
            with f.open(encoding='utf8',newline='') as stream:
                return list(csv.reader(stream))
        check(read(a),read(b))
    else:
        check(json.loads(a.read_bytes()),json.loads(b.read_bytes()))
    return False


def main(dst,only):
    if not __debug__:
        raise RuntimeError('Assertions required')
    dst.mkdir(parents=True)
    call('check_portable.py')
    call('check_small.py')
    call('check_intervals.py')
    call('inference.py',ROOT/'data',dst/'storm')
    call('verify_results.py',ROOT/'data',dst/'storm')
    groups={'storm':dst/'storm'}
    if not only:
        out=dst/'historical'
        call('panels.py',out,KIT)
        call('check_grid.py',out,out/'grid',LINK/'results/decisions.csv')
        call('gates.py',out/'grid',out/'grid')
        call('domains.py',out,dst/'domains')
        call('verify_demand.py',dst/'domains')
        call('demand_frontier.py',dst/'domains')
        groups.update(grid=out/'grid',domains=dst/'domains/results')
    digests={}
    count=0
    for name,actual in groups.items():
        prior=ROOT/'results'/name
        assert {p.name for p in actual.iterdir()}=={p.name for p in prior.iterdir()}
        for p in sorted(actual.iterdir()):
            count+=int(compare(p,prior/p.name))
            digests[name+'/'+p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
    (dst/'checks.json').open('x').write(json.dumps(digests,sort_keys=True,indent=2)+'\n')
    print(len(digests),'files verified,',count,'identical bytes')


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination',type=Path)
    p.add_argument('--storm-only',action='store_true')
    args=p.parse_args()
    main(args.destination.resolve(),args.storm_only)
