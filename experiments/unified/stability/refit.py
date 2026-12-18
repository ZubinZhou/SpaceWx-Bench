import os,sys
from pathlib import Path
for s in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS']:os.environ[s]='1'
ex=Path(os.environ['EXPERIMENTS'])
sys.path[:0]=[str(ex/s) for s in ['controls','neural','certify']]
from controlled import controlled_split,replace,np
from models import candidates,torch
from types import SimpleNamespace
import interface,flare,sklearn
torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)
print(sys.version,np.__version__,sklearn.__version__,torch.__version__)
tr=controlled_split("D5",clock_feature=True,screen=False).train
d=flare.source()
rows,queries,_=interface.splits('D5')
def array(rows):return np.array([[r['value_'+str(j)] if r['value_'+str(j)]!='' else np.nan for j in range(4)]+[r['cycle'],0] for r in rows],float)
x=array(rows);n=len(x);assert n==1062
x0=np.array([v+[c,0] for i,t,c,v,y in d['train']],float)
assert np.count_nonzero(~np.isclose(x,x0,equal_nan=True))==6 and np.isnan(x).sum()==np.isnan(x0).sum()+6
ix={(i,t):k for k,(i,t) in enumerate(zip(tr.issue,tr.target))}
take=[ix[r['issue_utc'],r['target_utc']] for r in rows]
assert np.allclose(x0,tr.x[take],equal_nan=True) and np.all(tr.y[take]==[r['y'] for r in rows])
def aligned(v):return replace(tr,**{s:getattr(tr,s)[take] for s in ['issue','target','group','y']},x=v,weight=np.full(n,1/n))
test=SimpleNamespace(x=array(queries))
p=np.array([z[1:] for r,z in flare.queries(d)])
out={}
for mode,data in [('full',tr),('matched',aligned(x0)),('entrant',aligned(x))]:
 preds=[]
 for name,seed in [('ridge',0),('boost',0),('mlp',17)]:
  gen=candidates('D5',name,data,seed);next(gen);k,f=next(gen)
  preds.append(f(test))
 z=np.column_stack(preds);diff=np.abs(p-z).max(0)
 print(mode,len(data),diff)
 out[mode]=z
np.savez('refit.npz',**out)
