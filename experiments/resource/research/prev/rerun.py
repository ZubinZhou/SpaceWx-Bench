"""Replace only the P0 short-input radio forecasts in the new comparison."""
from prep import *
import subprocess as sp
from datetime import datetime
py=sys.executable
def run(*cmd,cwd=home):sp.run([py,'-Bs',*cmd],cwd=cwd,check=True)
from spacewx.core import read as core_read
D=core_read('D6','test')
keys={r['sha256']:r['origin'] for r in read(ex/'radio/data/documents.csv')}
assert len(D)==3012
for r in D:
 if r['prior']:
  assert (date.fromisoformat(r['issue_utc'][:10])-date.fromisoformat(keys[r['prior_id']])).days==int(r['lead_h'])//24+1
print('prior',sum(bool(r['prior']) for r in D))
assert 'complete' in Path('aligned.log').read_text()
os.environ['PYTHONPATH']=str(prior/'src')
for m in ['bolt','chronos2']:
 def call(cmd,*args):run('experiments/certify/run.py',cmd,'T3',*args,cwd=prior/'src')
 call('compare','--data',prior/'demo/T3','--predictions',home/f'aligned/{m}.csv','--reference','trend','--out',home/f'reports/T3{m}')
 call('replay','--report',home/f'reports/T3{m}','--out',home/f'reports/replay{m}')
for f,folder in [('sensitivity','final'),('cases','case_final'),('attribution','attr_final')]:
 s=Path(f+'.py').read_text()
 s=s.replace("prior/'radio1/", "home/'aligned/").replace("prior/f'radio1/","home/f'aligned/").replace("prior/f'score1/","home/f'reports/")
 if f=='sensitivity':
  s=s.replace(' pool=defaultdict(list)',""" if k=='D6':
  for m in ('bolt','chronos2'):P[m]=np.load(home/f'aligned/{m}.npy')
 pool=defaultdict(list)""")
 Path('aligned_'+f+'.py').write_text(s)
 run('aligned_'+f+'.py',folder)
print('complete')
