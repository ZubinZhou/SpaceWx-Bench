from pathlib import Path
import csv,os,sys,numpy as np,json,hashlib
here=Path.cwd(); F=here.parent/'models';R=here/'runs'
sys.path.insert(0,str(F))
from prepare import get,panels,write,repo
from compare import aggregate
from spacewx.selection import ridge
E=repo/'experiments'
def read(f):return list(csv.DictReader(open(f,encoding='utf-8-sig')))
# Use published target-history ridge feature generation and selection.
src=(E/'resource/matched.py').read_text()
choices=[]
exec(src[src.index('def reg('):src.index("for k in ['D1'")])
def solar(s,n):
 def make(a):
  dates=np.array(a.issue,dtype='U10').astype('datetime64[D]').astype('int64')
  hist=dict(zip(dates,a.x[:,0]))
  x=np.array([[hist.get(i-j,np.nan) for j in range(n-1,-1,-1)] for i in dates])
  idx=np.where(np.isfinite(x),np.arange(n),-1)
  idx=np.maximum.accumulate(idx,axis=1)
  ix=np.where(idx>=0,idx,np.argmax(np.isfinite(x),axis=1)[:,None])
  return np.take_along_axis(x,ix,axis=1)
 train,test=make(s.train),make(s.test);p=rule(s,'D6')
 for h in (21,45,69):
  i,j=[np.isfinite(a.x[:,0])&(a.x[:,4]==h) for a in [s.train,s.test]]
  coef=np.linalg.lstsq(train[i],s.train.y[i],rcond=None)[0]
  p[j]=np.maximum(0,test[j]@coef)
 return p
def rule(s,k):
 x=s.test.x
 if k=='D6':return np.where(np.isfinite(x[:,0]),x[:,0],x[:,3])
 x=x.reshape(len(x),24,-1)[:,-1,0]
 return np.where(np.isfinite(x),x,s.train.weight@s.train.y)
def equal(s,k):
 x=s.test.x;p=rule(s,k)
 for h in ([21,45,69] if k=='D6' else [0]):
  use=np.isfinite(x[:,0] if h else x.reshape(len(x),24,-1)[:,-1,0])
  if h:use&=x[:,4]==h
  p[use]=reg(k,s,h,False)(x[use])
 return p
def pred(s,k):
 key=k+'_'+s.fold
 D=np.load(F/'private'/(key+'.npz'))
 assert s.test.y is None and max(s.train.target)<min(s.val.issue) and max(s.val.target)<min(s.test.issue)
 for col,v in zip(['x','y','w','V','Y','W','T'],[s.train.x,s.train.y,s.train.weight,s.val.x,s.val.y,s.val.weight,s.test.x]):
  np.testing.assert_allclose(D[col],v,rtol=1e-13,atol=1.e-12,equal_nan=True)
 assert list(D['columns'])==list(s.train.columns)
 orig=next(q for q in read(F/'splits.csv') if q['prefix']==key)
 z=ridge(s.train,float(orig['alpha']),k in ('D4','D5','KP'))(s.test)
 if k=='D6':z=np.maximum(0,z)
 np.testing.assert_allclose(D['reference'],z,atol=1e-8)
 tree=np.load(F/'private/trees'/(key+'_lightgbm_17.npz'))['pred']
 P={'ridge':z[None],'LightGBM':tree[None]}
 if k in ('D1','D2','D3','D6'):
  P.update(rule=rule(s,k)[None],history=equal(s,k)[None],TimesFM=np.load(R/(key+'_TimesFM.npy'))[None])
  if k=='D6':
   for n in (27,81):P['Direct'+str(n)]=solar(s,n)[None]
 names=['CatBoost']
 if k in ('D1','D2'):names+=['MagNetAdapt']
 for m in names:
  p=R/f'{key}_{m}.npz'
  if p.exists():P[m]=np.load(p)['pred'][None]
 if k in ['D1','D2','D3']:
  for name in ['PatchTST','iTransformer','DLinear']+(['LSTM'] if k=='D2' else []):
   fs=[R/f'{key}_{name}_{seed}.npz' for seed in (17,43)]
   if all(f.exists() for f in fs):
    P[name]=np.stack([np.load(f)['pred'] for f in fs])
   elif 'partial' not in sys.argv:raise RuntimeError(fs)
 if 'partial' not in sys.argv:assert all(m in P for m in names)
 for v in P.values():assert np.isfinite(v).all() and v.shape[1]==len(s.test)
 return P
def evaluate():
 os.chdir(F)
 methods=read(E/'resource/development.csv');matches=read(E/'resource/model/metrics.csv')
 records=[]; annual=[]; contrasts=[]
 for k in ['D1','D2','D3','D6','D4','D5','KP']:
  task='D7' if k=='KP' else k
  ds,parts=get(k);allp=[pred(s,k) for s in parts]
  P={m:np.concatenate([u[m] for u in allp],axis=1) for m in allp[0] if all(m in u for u in allp)}
  for name,rows in panels(k,ds,parts).items():
   ref,=[a for a in methods if a['task']==task and a['panel']==name]
   pri=task in ['D1','D2','D3','D6'] or name.endswith({'D4':'/header/2/gfz','D5':'/header/2/edited','D7':'/header/24/gfz'}.get(task,'-'))
   subsets={'all':rows}
   if k in ['D1','D2','D3','D6']:
    X=np.concatenate([s.test.x for s in parts])
    ok=np.isfinite(X[:,0] if k=='D6' else X.reshape(len(X),24,-1)[:,-1,0])
    if not ok.all():subsets['direct']=[z for z in rows if ok[z[0]]]
   for subset,A in subsets.items():
    baselines=['ridge','LightGBM']+(['history','rule'] if 'history' in P else [])
    for base in baselines:
     for v in aggregate(k,A,{'classic':P[base],**P}):
      if v['span_days'] not in [28,0] or v['model']=='classic':continue
      m=v['model']
      if subset=='all' and m in ('ridge','rule'):assert abs(float(ref[m])-v['loss'])<1.e-7,(k,m,v)
      if m=='history':
       q,=[q for q in matches if q['task']==task and q['panel']==name and q['subset']==subset and q['model']=='matched']
       assert abs(v['loss']-float(q['loss']))<1e-7
      if base=='ridge':records.append(dict(task=task,panel=name,main=int(pri),subset=subset,**v))
      if pri:contrasts.append(dict(task=task,panel=name,subset=subset,baseline=base,**v))
   if k in ['D1','D2','D6']:
    fold_id=np.concatenate([[s.fold]*len(s.test) for s in parts]) if k!='D6' else np.array([i[:4] for i in parts[0].test.target])
    for year in sorted(set(fold_id)):
     sub=[q for q in rows if fold_id[q[0]]==year and q[3]!='']
     if not sub:continue
     ii=np.array([q[0] for q in sub]);y=np.array([float(q[3]) for q in sub])
     for m,z in P.items():
      err=abs(z[:,ii]-y)
      annual.append(dict(task=k,panel=name,year=year,model=m,n=len(y),loss=(err.mean(1) if k=='D6' else np.sqrt((err**2).mean(1))).mean()))
  print(task,sorted(P),flush=True)
 for name,obj in [('scores',records),('annual',annual),('contrasts',contrasts)]:
  write(here/(('pilot_' if 'partial' in sys.argv else '')+name+'.csv'),obj)
if __name__=='__main__':evaluate()
