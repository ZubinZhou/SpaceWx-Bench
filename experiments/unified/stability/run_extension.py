"""Rebuild numerical tables from the complete repository on Windows x64, Python 3.11, NumPy 2.2.6 and MSVC."""
import os,sys,shutil,subprocess as sp,csv,hashlib
from pathlib import Path
src=Path(__file__).resolve().parent
def main(ex,dest):
 dest.mkdir()
 env=dict(os.environ,EXPERIMENTS=str(ex),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1')
 for p in [*src.glob('*.py'),src/'refit.npz',src/'DESIGN.md']:
  if p.name in ['grid.py','methods.py','stress.py','more.py','independent.py','summary.py','days.py','refit.npz','DESIGN.md']:shutil.copyfile(p,dest/p.name)
 for f in ['engine.cpp','PLAN.md','protocol.py','reverse.py']:
  shutil.copyfile(ex/'unified/matrix'/f,dest/f)
 def run(*args):sp.run(args,check=True,env=env,cwd=dest)
 run('cl','/O2','/EHsc','/LD','/nologo','engine.cpp')
 run(sys.executable,ex/'certify/options/export.py','options')
 for script in ['grid','independent','days','stress','more','methods','summary']:
  run(sys.executable,'-u',script+'.py')
  for f in (dest/'out').glob('*.csv'):
   if f.name!='timing.csv':
    assert f.read_bytes()==(src/'out'/f.name).read_bytes(),f.name
  print('verified',script,flush=True)
 assert sorted(p.name for p in (dest/'out').glob('*.csv'))==sorted(p.name for p in (src/'out').glob('*.csv'))
if __name__=='__main__':main(Path(sys.argv[1]).resolve()/'experiments',Path(sys.argv[2]).resolve())
