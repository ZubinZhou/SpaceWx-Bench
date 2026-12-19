from studyio import *
from itertools import product
ds,parts,panels=inputs('D6')
leads=[21,45,69]
modes=['change','level']
models=['ridge','cnn','lstm']
work=here/'work'
d=None
M={};selection=[];sep=[];digest={}
for h in leads:
 ref=panels[str(h)]
 t=np.array([a[1] for a in ref])
 y=np.array([a[3] for a in ref],float)
 if d is None:d=t;truth=y
 assert np.array_equal(d,t) and np.array_equal(truth,y) and len(t)==len(set(t))==1004
 data=work/f'F{h}.npz'
 f=np.load(data,allow_pickle=False)
 assert np.array_equal(d,f['t_date']) and 'yt' not in f
 assert [len(f[k]) for k in 'avt']==[2192,694,1004]
 M[h,'last']=abs(y-f['t'][:,-1])
 for mode,kind in product(modes,models):
  neural=kind!='ridge'
  seeds=[17,43,101] if neural else [0]
  check=[.0005,.001,.002] if neural else [.001,.1,1.]
  name=kind+'_'+mode
  rows=read(out/f'fit_{kind}_{h}_{mode}.csv')
  assert [(float(r['option']),int(r['seed'])) for r in rows]==list(product(check,seeds))
  options={}
  pred=[]
  for r in rows:
   seed=int(r['seed']);lr=float(r['option'])
   assert (r['mode'],r['model'],int(r['lead']))==(mode,kind,h)
   if neural:
    key=(seed,len(f['a']))
    assert digest.setdefault(key,r['batch'])==r['batch']
    batch=np.random.default_rng(seed).integers(0,len(f['a']),size=(500,64))
    assert hashlib.sha256(batch.tobytes()).hexdigest()==r['batch']
   fn=work/f'{kind}-{mode}-{h}-{lr}-{seed}.npz'
   assert sha(fn)==r['digest']
   with np.load(fn,allow_pickle=False) as z:
    assert list(z['stamp'])==[sha(here/'BASELINE.md'),sha(here/'fit6.py'),sha(data)]
    err=abs(z['valid']-f['yv']).mean()
    equal(float(r['val_mae']),err)
    options.setdefault(lr,[]).append(err)
  opt=min(options,key=lambda k:np.mean(options[k]))
  for r in rows:
   assert int(r['chosen'])==int(float(r['option'])==opt)
   if int(r['chosen']):
    seed=int(r['seed'])
    with np.load(work/f'{kind}-{mode}-{h}-{opt}-{seed}.npz') as z:
     err=abs(y-z['test'])
     assert np.all(np.isfinite(err)) and len(err)==len(d)
    pred.append(err);sep.append(dict(lead=h,model=kind,target=mode,option=opt,seed=seed,test=err.mean(),validation=r['val_mae']))
  M[h,name]=np.mean(pred,axis=0)
  selection.append(dict(lead=h,model=kind,target=mode,option=opt,seeds=len(seeds),train=len(f['a']),val=len(f['v']),test=len(f['t']),validation=np.mean(options[opt]),test_mae=M[h,name].mean(),min_seed=min(z.mean() for z in pred),max_seed=max(z.mean() for z in pred),params=r['parameters'],total_fit_seconds=sum(float(q['seconds']) for q in rows)))
save('d6_selection',selection);save('d6_seeds',sep)
columns=['last']+[m+'_'+s for s in modes for m in models]
pairs=[(k+'_'+m,'cnn_'+m) for m in modes for k in ['ridge','lstm']]+[(k+'_level',k+'_change') for k in models]+[('last',k+'_change') for k in models]
stats=[];blocks=[];points=[]
for h in ['all',*leads]:
 E=np.column_stack([np.mean([M[i,k] for i in leads],axis=0) if h=='all' else M[h,k] for k in columns])
 Y=d.astype('U4')
 for year in ['all',*sorted(set(Y))]:
  mask=Y==year if year!='all' else np.ones(len(d),bool)
  if h!='all' and year!='all':continue
  v=E[mask]
  points.append(dict(lead=h,year=year,n_dates=len(v),**dict(zip(columns,v.mean(0)))))
  for span in ([28,14,56] if h=='all' and year=='all' else [28]):
   pt,draw,g,n,s=block(d[mask],v,span,20261219+600+span)
   if year=='all':
    for i in range(len(n)):blocks.append(dict(lead=h,days=span,year=g[i]+1970,block=i,n=n[i],**dict(zip(columns,s[i]))))
   for a,b in pairs:
    i=columns.index(a);j=columns.index(b)
    stats.append(dict(lead=h,year=year,days=span,a=a,b=b,n_dates=len(v),blocks=len(n),**inference(pt[i]-pt[j],draw[:,i]-draw[:,j])))
print(points[0]);print(stats[0])
save('d6_paired',stats);save('d6_scores',points);save('d6_blocks',blocks)

