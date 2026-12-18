"""Reproduce all matrix CSVs on Windows x64 from a pinned repository and this source directory."""
import os,sys,subprocess as sp,shutil,hashlib,csv,time,json
from pathlib import Path
src=Path(__file__).resolve().parent
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def table(f):
 with f.open(encoding='utf-8-sig',newline='') as g:return list(csv.DictReader(g))
def main(repo,output):
 ex=repo.resolve()/'experiments';folder=output.resolve()
 assert __debug__ and sys.version_info[:2]==(3,11)
 assert (ex/'support/SHA256SUMS').is_file()
 folder.mkdir()
 for p in [*src.glob('*.py'),src/'engine.cpp',src/'PLAN.md']:shutil.copyfile(p,folder/p.name)
 env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONUTF8='1',EXPERIMENTS=str(ex),PYTHONDONTWRITEBYTECODE='1')
 def run(*cmd):
  tic=time.perf_counter()
  sp.run(cmd,cwd=folder,env=env,check=True)
  print('seconds',cmd[-1],round(time.perf_counter()-tic,2),flush=True)
 py=[sys.executable,'-B','-u']
 run('cl','/O2','/EHsc','/LD','/nologo','engine.cpp')
 run(*py,ex/'certify/options/export.py','options')
 for a in ('matrix.py out','reverse.py','verify.py','report.py','bench.py','performance.py','test.py','calcheck.py'):
  run(*py,*a.split())
 if (src/'out').exists():
  for f in (src/'out').glob('*.csv'):
   p=folder/'out'/f.name
   if f.name=='timing.csv':continue
   if f.name=='benchmark.csv':
    def skip(file):return [{k:v for k,v in r.items() if '_ms' not in k} for r in table(file)]
    assert skip(f)==skip(p)
   elif sha(f)!=sha(p):assert table(f)==table(p),f.name
  print('All comparable tables agree.')
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
