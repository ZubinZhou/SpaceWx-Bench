from studyio import *
import torch
from torch import nn
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.use_deterministic_algorithms(True)
from itertools import product
from datetime import datetime
work=here/'work'
class Net(nn.Module):
 def __init__(self,cnn):
  super().__init__()
  self.cnn=cnn
  if cnn:
   self.conv=nn.Sequential(nn.ReplicationPad1d((1,0)),nn.Conv1d(1,16,14,2),nn.BatchNorm1d(16),nn.ReLU(),
    nn.ReplicationPad1d((1,0)),nn.MaxPool1d(4,2),nn.ReplicationPad1d((1,0)),nn.Conv1d(16,32,4,2),nn.BatchNorm1d(32),nn.ReLU(),nn.MaxPool1d(2,2))
  self.one=nn.LSTM(32 if cnn else 1,64,batch_first=True)
  self.two=nn.LSTM(64,32,batch_first=True)
  self.last=nn.Linear(32,1)
 def forward(self,x):
  y=self.conv(x[:,None,:]).transpose(1,2) if self.cnn else x[:,:,None]
  z=self.one(y)[0]
  return self.last(self.two(z)[0][:,-1]).squeeze(1)
def train(h,mode,kind):
 f=work/f'F{h}.npz'
 data=np.load(f,allow_pickle=False)
 assert 'yt' not in data
 mu,sd=data['a'].mean(),data['a'].std()
 a,v,t=[(data[x]-mu)/sd for x in 'avt']
 dy,dv,dt=[data[x][:,-1] if mode=='change' else np.zeros(data[x].shape[0]) for x in 'avt']
 y=data['ya']-dy
 ym,ys=y.mean(),y.std()
 y=(y-ym)/ys
 rows=[]
 seeds=[17,43,101] if kind!='ridge' else [0]
 params=[.0005,.001,.002] if kind!='ridge' else [.001,.1,1.]
 for lr in params:
  for seed in seeds:
   target=work/f'{kind}-{mode}-{h}-{lr}-{seed}.npz'
   stamp=[sha(here/'BASELINE.md'),sha(here/'fit6.py'),sha(f)]
   if not target.exists():
    start=time.perf_counter()
    if kind=='ridge':
     xc=a.mean(0);z=a-xc
     b=np.linalg.solve(z.T@z/len(a)+lr*np.eye(81),z.T@y/len(a))
     pred=lambda x:(x-xc)@b
     nparam=82;sequence='fixed'
    else:
     torch.manual_seed(seed)
     order=np.random.default_rng(seed).integers(0,len(a),size=(500,64))
     sequence=hashlib.sha256(order.tobytes()).hexdigest()
     model=Net(kind=='cnn')
     nparam=sum(p.numel() for p in model.parameters())
     opt=torch.optim.Adam(model.parameters(),lr=lr)
     X,Y=torch.tensor(a,dtype=torch.float32),torch.tensor(y,dtype=torch.float32)
     model.train()
     for idx in order:
      opt.zero_grad(set_to_none=True)
      loss=(model(X[idx])-Y[idx]).square().mean()
      loss.backward()
      nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
      opt.step()
     @torch.no_grad()
     def pred(x):
      model.eval()
      return torch.cat([model(z) for z in torch.from_numpy(x).float().split(96)]).numpy().astype(float)
    valid=np.maximum(0,pred(v)*ys+ym+dv)
    test=np.maximum(0,pred(t)*ys+ym+dt)
    val=np.mean(abs(valid-data['yv']))
    assert np.isfinite(test).all() and np.isfinite(val)
    tmp=target.with_suffix('.part.npz')
    np.savez(tmp,test=test,valid=valid,val=val,stamp=stamp,wall=time.perf_counter()-start,params=nparam,sequence=sequence)
    os.replace(tmp,target)
   with np.load(target) as pack:
    assert list(pack['stamp'])==stamp
    equal(pack['val'],abs(data['yv']-pack['valid']).mean())
    rows.append(dict(lead=h,mode=mode,model=kind,option=lr,seed=seed,val_mae=float(pack['val']),seconds=round(float(pack['wall']),3),parameters=int(pack['params']),batch=str(pack['sequence']),digest=sha(target)))
   print(datetime.now().isoformat(timespec='seconds'),kind,h,mode,lr,seed,rows[-1]['seconds'],flush=True)
 best=min(params,key=lambda x:np.mean([r['val_mae'] for r in rows if r['option']==x]))
 for r in rows:r['chosen']=int(best==r['option'])
 save(f'fit_{kind}_{h}_{mode}',rows)
if __name__=='__main__':
 print(sys.version,torch.__version__,np.__version__,flush=True)
 for mode,h,model in product(('change','level'),(21,45,69),sys.argv[1:]):train(h,mode,model)

