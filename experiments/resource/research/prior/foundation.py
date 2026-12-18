"""Zero-shot median forecasts on development panels, no cross-origin attention."""
from pathlib import Path
import os,sys,json,hashlib,zipfile,time
from tempfile import TemporaryDirectory
import numpy as np, torch
from spacewx import load_dataset
from compare import collect,panels,aggregate,write
fit,weights,out=map(Path,sys.argv[1:4])
out.mkdir()
torch.set_num_threads(4)
torch.set_num_interop_threads(1)
H={'chronos_public/chronos_forecasting-2.3.2-py3-none-any.whl':'0f0d9a1972f252d6cf584b9fa749bd1b389b3c1cf05a889c4130cb10652c2117',
'chronos_public/einops-0.8.2-py3-none-any.whl':'54058201ac7087911181bfec4af6091bb59380360f069276601256a76af08193',
'chronos_public/config.json':'278f0086733031635fb1c861cb01c1bad6477420c7fcb19381a2993e335785e0',
'chronos_public/model.safetensors':'75068728d376d2bec670379eeef4bfb4d24c0cfe24d957451f8d19b447030a32',
'chronos2_public/config.json':'ef1143bfdc9c0376d9a056eefca46cb4b1ec3d0ffacd541ff56feb40fb708031',
'chronos2_public/model.safetensors':'ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42'}
tmp=TemporaryDirectory()
for f,h in H.items():
 assert hashlib.sha256((weights/f).read_bytes()).hexdigest()==h
 if f.endswith('.whl'):
  with zipfile.ZipFile(weights/f) as z:z.extractall(tmp.name)
sys.path.insert(0,tmp.name)
from chronos import Chronos2Pipeline,BaseChronosPipeline
models={}
for name,folder,c in [('bolt','chronos_public',BaseChronosPipeline),('chronos2','chronos2_public',Chronos2Pipeline)]:
 models[name]=c.from_pretrained(str((weights/folder).resolve()),dtype=torch.float32,local_files_only=True)
 print(name,sum(p.numel() for p in models[name].model.parameters()))
@torch.inference_mode()
def forecast(name,x,steps):
 ctx=torch.tensor(x,dtype=torch.float32)
 kw={'prediction_length':steps,'quantile_levels':[.5],'batch_size':64}
 if name=='bolt':
  kw.pop('batch_size')
  if steps>64:kw['limit_prediction_length']=False
  y,_=models[name].predict_quantiles(ctx,**kw)
  return y[:,:,0].cpu().numpy()
 y,_=models[name].predict_quantiles(ctx[:,None,:],cross_learning=False,**kw)
 return np.stack([v[0,:,0].cpu().numpy() for v in y])
stats=[]; meta=[]
for k in ['D1','D2','D6','D3']:
 ds=load_dataset(k,fit/'local'/k if k!='D6' else None)
 parts=list(ds.splits())
 preds=[]
 for s in parts:
  d=collect(fit/'run'/k,s,[],[])
  X=s.test.x
  if k=='D6':
   x=X[:,[2,0]]
   step=((X[:,4]+3)/24).astype(int)
  else:
   x=X.reshape(len(X),24,-1)[:,:,0]
   step=np.full(len(x),74 if k=='D1' else 26)
  ok=np.isfinite(x[:,-1])
  for name in models:
   start=time.time()
   idx=np.where(ok)[0]
   def infer(i):return forecast(name,x[i],int(step.max()))[np.arange(len(i)),step[i]-1]
   y=d['rule'].astype(float).copy()
   for j in range(0,len(idx),64):
    a=idx[j:j+64]
    y[0,a]=infer(a)
   err=max(abs(float(infer([i])[0])-y[0,i]) for i in idx[[0,-1]])
   assert err<.01 and np.isfinite(y).all()
   d[name]=y
   np.save(out/(k+'_'+s.fold+'_'+name+'.npy'),y)
   r=dict(task=k,fold=s.fold,model=name,n=len(ok),direct=int(ok.sum()),fallback=int((~ok).sum()),error=err,seconds=time.time()-start)
   meta.append(r);print(r)
  preds.append(d)
 P={m:np.concatenate([a[m] for a in preds],axis=1) for m in ('rule','classic','chronos2','bolt')}
 for panel,rows in sorted(panels(k,ds,parts).items()):
  stats.extend(dict(task=k,panel=panel,**row) for row in aggregate(k,rows,P))
write(out/'scores.csv',stats);write(out/'coverage.csv',meta)
print('complete')
