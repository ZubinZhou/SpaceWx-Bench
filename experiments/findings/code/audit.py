from fit import *
import os
def verify(path):
 meta=json.loads(path.read_bytes())
 stem=path.stem;model=meta['model']
 key=stem.split('_'+model+'_')[0]
 src=F/'private'/(key+'.npz')
 assert sha(src)==meta['source'] and meta['pack']==sha(path.with_suffix('.npz'))
 d=np.load(src);z=np.load(path.with_suffix('.npz'))
 train,v,t,mu,sd=inputs(d,model)
 net=Forecast(model,t.shape[2]//2)
 net.load_state_dict({k:torch.tensor(z[k]) for k in z.files if k!='pred'},strict=True)
 net.eval()
 @torch.no_grad()
 def predict(x):
  return np.concatenate([net(b).numpy().astype('f8') for b in x.split(512)])*sd+mu
 val=d['W']@(predict(v)-d['Y'])**2
 m=min(meta['validation'],key=lambda r:r[1])
 assert m[0]==meta['pick'] and np.isclose(m[1],val,rtol=1e-6)
 np.testing.assert_allclose(predict(t),z['pred'],atol=5.e-5,rtol=1.e-5)
 return dict(key=key,model=model,seed=meta['seed'],epoch=m[0],seconds=meta['seconds'],params=meta['params'],best=val,sha=meta['pack'])
torch.set_num_threads(1)
rows=[]
for path in sorted(Path('runs').glob('*.json')):
 rows.append(verify(path))
 print(path.stem,flush=True)
for p in Path('runs').glob('*MagNetAdapt.npz'):
 d=np.load(p)
 np.testing.assert_allclose(d['pred'],d['raw'].mean(0))
 assert d['validation'].shape==(2,3,2) and np.isfinite(d['validation']).all()
if 'partial' not in sys.argv:
 assert len(rows)==60
 with open('reloaded.csv','w',newline='') as g:
  w=csv.DictWriter(g,list(rows[0]));w.writeheader();w.writerows(rows)
print('checkpoints',len(rows))
