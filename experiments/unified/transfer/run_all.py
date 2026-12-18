"""Run with Python 3.11 + NumPy 2.2.6 in an x64 MSVC shell, keeping RAW untouched."""
import sys,os,shutil,hashlib,time,subprocess as sp,json
from pathlib import Path
src=Path(__file__).resolve().parent
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def run(repo,raw,dest):
 ex=repo/'experiments';ext=ex/'reliability/external'
 assert __debug__ and sys.version_info[:2]==(3,11)
 assert (ex/'support/SHA256SUMS').is_file()
 assert sha(src/'baseline.csv')=='c148ca884f9f84d15809cf41f0be19f6e4a13a1acfc37c508754adebdea6d192'
 dest.mkdir();(dest/'out').mkdir()
 for name in ['kpcheck.py','history.py','cyclone.py','p1audit.py','commoncheck.py','protocol.py','reverse.py','engine.cpp','P1.md','PLAN.md','baseline.csv']:shutil.copyfile(src/name,dest/name)
 env=dict(os.environ,EXPERIMENTS=str(ex),EP_DIR=str(dest),OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
 py=[sys.executable,'-u','-B']
 def invoke(*args):
  tic=time.perf_counter();sp.run(args,env=env,cwd=dest,check=True)
  print('elapsed (s)',Path(str(args[-1])).name,round(time.perf_counter()-tic,2),flush=True)
 files=json.loads((ext/'sources/nhc.json').read_bytes())
 for name,last,h in files:
  assert sha(raw/name)==h
  (dest/name).parent.mkdir(exist_ok=True);shutil.copyfile(raw/name,dest/name)
 print('NHC source file hashes',len(files))
 shutil.copytree(ext/'reference',dest/'reference')
 invoke(*py,ext/'extract.py')
 invoke(*py,ext/'prepare.py','EP')
 invoke('cl','/nologo','/O2','/EHsc','/LD','engine.cpp')
 invoke(*py,ex/'certify/options/export.py','options')
 for name in ['cyclone.py','kpcheck.py','history.py','p1audit.py']:invoke(*py,name)
 a={f.name:sha(f) for f in (src/'out').glob('*.csv')}
 b={f.name:sha(f) for f in (dest/'out').glob('*.csv')}
 assert len(b)==26 and b==a,sorted(k for k in set(a)|set(b) if a.get(k)!=b.get(k))
 print('Verified all',len(a),'result CSV files byte for byte.')
if __name__=='__main__':run(*(Path(x).resolve() for x in sys.argv[1:]))
