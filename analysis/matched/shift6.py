from studyio import *
_,parts,panels=inputs('D6')
work=here/'work';modes=['level','change'];models=['cnn','lstm','ridge']
sel=read(out/'d6_seeds.csv')
store={};ref=[];result=[]
for h in [21,45,69]:
 f=np.load(work/f'F{h}.npz')
 y=np.array([float(r[-1]) for r in panels[str(h)]])
 for kind,w in zip(['train','validation','test'],[f['ya'],f['yv'],y]):
  ref.append(dict(split=kind,lead=h,n=len(w),mean=w.mean(),q05=np.quantile(w,.05),q50=np.median(w),q95=np.quantile(w,.95),max=w.max(),above_training_max=np.sum(w>f['ya'].max())))
 for mode in modes:
  for model in models:
   for row in sel:
    if (model,mode,h)!=(row['model'],row['target'],int(row['lead'])):continue
    seed=row['seed'];opt=row['option']
    x=np.load(work/f'{model}-{mode}-{h}-{opt}-{seed}.npz')['test']
    equal(abs(y-x).mean(),float(row['test']))
    store.setdefault((mode,model,seed),[]).append(x-y)
save('d6_distribution',ref)
cut=np.quantile(f['ya'],.95)
for (mode,model,seed),trials in store.items():
 v=np.stack(trials)
 for level,mask in [('all',np.ones(len(y),bool)),('over_train_p95',y>cut),('within_train_p95',y<=cut)]:
  z=v[:,mask]
  result.append(dict(mode=mode,model=model,seed=seed,band=level,cut=cut,n_dates=int(mask.sum()),mae=abs(z).mean(),bias=z.mean(),under_rate=np.mean(z<0),mean_truth=y[mask].mean(),mean_prediction=y[mask].mean()+z.mean()))
save('d6_shift',result)
print(ref[:3])
for r in result:
 if r['band']=='all':print(*(r[k] for k in ['mode','model','seed']),*[round(r[k],2) for k in ['mae','bias','mean_prediction']])
for m in ['level','change']:
 for g in ['over_train_p95','within_train_p95']:
  sub=[row for row in result if row['mode']==m and row['model']=='cnn' and row['band']==g]
  print(m,g,cut,sub[0]['n_dates'],np.mean([z['mae'] for z in sub]),np.mean([z['bias'] for z in sub]))

