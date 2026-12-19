import numpy as np,os,sys,csv,hashlib,json,time
from pathlib import Path
F=Path('../models')
sys.path[:0]=[str(F/'lib'),os.environ['SWCACHE']+'/tab']
def feature(x,k):
 import warnings
 z=x.reshape(len(x),24,-1)
 if k=='D2':
  v,n,bz=z[:,:,1],z[:,:,2],z[:,:,3]
  z=np.concatenate([z,(v*np.maximum(0,-bz))[...,None],(n*v**2)[...,None]],2)
 out=[z[:,-1,:]]
 with warnings.catch_warnings():
  warnings.simplefilter('ignore',RuntimeWarning)
  for l in (3,6,12,24):
   a=z[:,-l:]
   out.extend([np.nanmean(a,1),np.nanstd(a,1),np.nanmin(a,1),np.nanmax(a,1),a[:,-1]-a[:,0],np.isfinite(a).mean(1)])
 return np.column_stack(out)
def mag(d,k):
 import lightgbm as lgb,torch
 from torch import nn
 torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
 x,v,t=[feature(d[j],k) for j in ['x','V','T']]
 w,y,Y,W=[d[j] for j in ['w','y','Y','W']]
 gb=lgb.train(dict(objective='regression',num_leaves=15,learning_rate=.05,seed=17,num_threads=1,force_col_wise=True,deterministic=True,verbosity=-1),lgb.Dataset(x,y,weight=w*len(w)),num_boost_round=120)
 pred=[gb.predict(t,num_threads=1)]
 mu=np.nanmean(x,0);sig=np.nanstd(x,0);sig[sig<1e-6]=np.inf
 center=w@y; scale=np.sqrt(w@(y-center)**2)
 X,V,T=[torch.tensor(np.nan_to_num((z-mu)/sig),dtype=torch.float) for z in [x,v,t]]
 labels=torch.tensor((y-center)/scale,dtype=torch.float);ww=torch.tensor(w*len(y),dtype=torch.float)
 detail=[]
 for seed in [17,43]:
  torch.manual_seed(seed)
  net=nn.Sequential(nn.Linear(X.shape[1],64),nn.BatchNorm1d(64),nn.ReLU(),nn.Dropout(.1),nn.Linear(64,32),nn.BatchNorm1d(32),nn.ReLU(),nn.Dropout(.1),nn.Linear(32,1))
  opt=torch.optim.AdamW(net.parameters(),lr=.002);best=np.inf;record=[]
  for epoch in range(1,13):
   net.train()
   for i in torch.randperm(len(y)).split(512 if k=='D2' else 64):
    if len(i)<2:continue
    loss=((net(X[i]).flatten()-labels[i]).square()*ww[i]).mean()
    opt.zero_grad();loss.backward();opt.step()
   if epoch in [4,8,12]:
    net.eval()
    with torch.no_grad():
     sc=W@((net(V).flatten().numpy()*scale+center-Y)**2)
     record.append([epoch,float(sc)])
     if sc<best:best=sc;P=net(T).flatten().numpy()*scale+center
  pred.append(P);detail.append(record)
 return np.stack(pred),detail
for row in csv.DictReader(open(F/'splits.csv')):
 k=row['task'];key=row['prefix'];kind=sys.argv[1];dest=Path('runs')/(key+'_'+kind+'.npz')
 if dest.exists() or kind=='MagNetAdapt' and k not in ['D1','D2']:continue
 t=time.time();d=np.load(F/'private'/(key+'.npz'))
 if kind=='CatBoost':
  from catboost import CatBoostRegressor,CatBoostClassifier
  prob=k in ['D4','D5','KP']
  model=(CatBoostClassifier if prob else CatBoostRegressor)(iterations=120,depth=6,random_seed=17,learning_rate=.05,thread_count=2,has_time=True,verbose=False,allow_writing_files=False)
  model.fit(d['x'],d['y'],sample_weight=d['w']*len(d['y']))
  z=model.predict_proba(d['T'])[:,1] if prob else model.predict(d['T'])
  if k=='D6':z=np.maximum(z,0)
  raw=z[None];info=[]
 else:
  raw,info=mag(d,k);z=raw.mean(0)
 assert np.isfinite(z).all() and len(z)==int(row['test'])
 np.savez(dest,pred=z,raw=raw,validation=np.array(info));print(dest,round(time.time()-t,2),flush=True)
