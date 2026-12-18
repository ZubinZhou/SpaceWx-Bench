"""Run from the full checkout with x64 MSVC on PATH. Choose a new output directory."""
from pathlib import Path
import shutil,os,sys,subprocess as sp,csv
src=Path(__file__).resolve().parent
def run(repo,d):
 assert __debug__
 ex=repo/'experiments';d.mkdir()
 for root,names in [(src,'decision.py enumerate.cpp audit.py cost.py efficiency.py DECISION.md'),(ex/'unified/matrix','protocol.py reverse.py engine.cpp PLAN.md'),(ex/'unified/transfer','kpcheck.py commoncheck.py P1.md')]:
  for f in names.split():shutil.copyfile(root/f,d/f)
 env=dict(os.environ,EXPERIMENTS=str(ex),OPENBLAS_NUM_THREADS='1',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
 def call(*args):sp.run(args,cwd=d,env=env,check=True)
 for s in ['engine','enumerate']:call('cl','/O2','/EHsc','/LD','/nologo',s+'.cpp')
 call(sys.executable,ex/'certify/options/export.py','options')
 for name in ['decision','audit','cost','efficiency']:call(sys.executable,'-u',name+'.py')
 for f in ['rosters.csv','calendar.csv','backup.csv','lock2025.json','lock2026.json']:
  assert (d/'out'/f).read_bytes()==(src/'out'/f).read_bytes(),f
 def metrics(f):
  with f.open(newline='') as g:return [x[:8] for x in csv.reader(g)]
 assert metrics(d/'out/efficiency.csv')==metrics(src/'out/efficiency.csv')
 print("All policy, forecast, calendar and non-timing efficiency checks passed.")
if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
