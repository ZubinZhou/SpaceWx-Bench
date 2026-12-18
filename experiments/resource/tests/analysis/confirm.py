import sys;sys.path.insert(0,'prev');from prep import *
import sklearn,torch,platform
print(platform.python_version(),np.__version__,torch.__version__,sklearn.__version__)
rows=[]
for k in ['D1','D3','D2']:
 if not Path(k+'deep.npz').is_file():continue
 ds=load_dataset(k,fit/'local'/k);parts=list(ds.splits())
 P=dict(np.load(k+'deep.npz'))
 R=panels(k,ds,parts)
 for model in ['mean','rule','ridge']:
  seeds=[0] if model!='patch' else [17,43,101]
  p=np.stack([np.concatenate([np.load(fit/'run'/k/s.fold/(model+'_'+str(i))/'prediction.npy') for s in parts]) for i in seeds])
  if model=='ridge':np.testing.assert_allclose(p,P['classic'])
  for panel,r in R.items():
   for u in aggregate(k,r,dict(classic=p,channel=P['channel'],patch=P['patch'])):
    if u['span_days'] in [28,0]:rows.append(dict(task=k,panel=panel,reference=model,**u))
 save('checks.csv',rows)
