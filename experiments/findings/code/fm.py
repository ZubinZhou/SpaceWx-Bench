from pathlib import Path
import os,sys,numpy as np,csv,json,hashlib,time
cache=Path(os.environ['SWCACHE'])
sys.path.insert(0,str(cache/'lib'))
from timesfm.timesfm_2p5 import timesfm_2p5_torch
import timesfm,torch
torch.set_num_threads(3)
torch.manual_seed(17)
p=cache/'model.safetensors'
with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==json.load(open('hftree.json'))[-1]['lfs']['oid']
assert not torch.cuda.is_available()
m=timesfm.TimesFM_2p5_200M_torch(torch_compile=False)
m.model.load_checkpoint(str(p),torch_compile=False)
m.compile(timesfm.ForecastConfig(max_context=32,max_horizon=128,normalize_inputs=True,per_core_batch_size=128,force_flip_invariance=True,infer_is_positive=True))
print('ready',torch.__version__)
root=Path('../models')
def run(x,h):
 z=np.empty(len(x))
 for j in range(0,len(x),1024):
  a=x[j:j+1024]
  with torch.inference_mode():q=m.forecast(horizon=h,inputs=list(a))[0][:,h-1]
  z[j:j+len(a)]=q
  print('predicted',j+len(a),len(x),flush=True)
 with torch.inference_mode():p=m.forecast(horizon=h,inputs=[x[-1],x[0]])[0][:,h-1]
 np.testing.assert_allclose(z[[-1,0]],p,atol=.005,rtol=1e-5)
 return z
for r in csv.DictReader(open(root/'splits.csv')):
 k=r['task'];label=r['prefix']
 if k not in ['D1','D2','D3','D6']:continue
 out=Path('runs')/(label+'_TimesFM.npy')
 if out.exists():continue
 d=np.load(root/'private'/(label+'.npz'));X=d['T'];t=time.time()
 if k!='D6':
  x=X.reshape(len(X),24,-1)[:,:,0]
  ok=np.isfinite(x[:,-1])
  z=np.full(len(x),d['w']@d['y']);z[ok]=run(x[ok],74 if k=='D1' else 26)
 else:
  z=X[:,3].copy()
  for h in [1,2,3]:
   valid=np.isfinite(X[:,0])&(X[:,4]==24*h-3)
   x=np.full((valid.sum(),h+1),np.nan);x[:,0]=X[valid,2];x[:,-1]=X[valid,0]
   z[valid]=run(x,h)
 assert np.isfinite(z).all()
 np.save(out,z);print(label,time.time()-t,flush=True)
