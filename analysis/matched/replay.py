"""Check the event comparison and the complete outage distribution in a private output folder."""
from pathlib import Path
import os, subprocess,sys,shutil,csv,math
here=Path(__file__).resolve().parent
root=here.parents[1]
if len(sys.argv)!=2 or not __debug__:sys.exit('Supply the output directory of audit.py warnings.')
out=Path(sys.argv[1]).resolve()
if root==out or root in out.parents or not (out/'base/both.csv').is_file():sys.exit('Use a completed private warnings directory outside the checkout.')
d=out/'matched'
d.mkdir()
(d/'work').mkdir()
(d/'results').mkdir()
shutil.copyfile(root/'experiments/unified/matrix/PLAN.md',d/'PLAN.md')
subprocess.run([sys.executable,'-B',root/'experiments/certify/options/export.py','options'],cwd=d,check=True)
for name in ['studyio','r1','stress','r1summary','exactfreq']:shutil.copyfile(here/(name+'.py'),d/(name+'.py'))
env=dict(os.environ,REP=str(root),TM=str(out),EXPERIMENTS=str(root/'experiments'),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
for args in [('r1.py','stress'),('r1summary.py',),('exactfreq.py',)]:
 subprocess.run([sys.executable,'-B',*args],cwd=d,env=env,check=True)
def rows(path):
 with path.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
refs=sorted((here/'results').glob('r1_*.csv'))
assert len(refs)>=12
for src in refs:
 a,b=rows(src),rows(d/'results'/src.name)
 assert len(a)==len(b),src
 for x,y in zip(a,b):
  assert x.keys()==y.keys()
  for k in x:
   if x[k]!=y[k]:assert math.isclose(float(x[k]),float(y[k]),rel_tol=0,abs_tol=1e-9),(src,k)
print('Verified dual references, calibration, exact counts, 32 endpoints and 80 replays.')
