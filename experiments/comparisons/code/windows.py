from base_exp import *
sys.path.insert(0,str(B))
from factorial import get,panels
info=[];rank=[];checks=[];ext=[];order=[]
for k in ['D1','D2','D3']:
 if len(sys.argv)>1 and k not in sys.argv[1:]:continue
 ds,parts=get(k)
 for name,rows in panels(k,ds,parts).items():
  ids,dates,g,y=map(np.array,zip(*[(i,u[:10],o,float(v)) for i,u,o,v in rows if v!='']))
  key=k+'_'+(name if k=='D3' else 'all')
  if k=='D3':
   ids=ids-rows[0][0]
   assert [r[0]-rows[0][0] for r in rows]==list(range(len(rows)))
   p=np.load(local/('D3_'+name+'_score.npz'))['test'][:,2:]
   for model in ['ridge','tree','DLinear','PatchTST','iTransformer']:
    if model in ['ridge','tree']:pred=p[:,int(model=='tree')][None]
    else:pred=np.stack([np.load(A/'runs'/f'D3_{name}_{model}_{s}.npz')['pred'] for s in [17,43]])
    data=np.load(F/'private'/('D3_'+name+'.npz'))
    valid=np.isfinite(data['T']).all(1)[ids]
    for kind,sel in [('all',np.ones(len(y),bool)),('complete',valid)]:
     err=(pred[:,ids]-y[None])**2
     pooled=np.sqrt(err[:,sel].mean(1)).mean()
     balanced=np.sqrt(np.mean([err[:,sel&(g==o)].mean(1) for o in sorted(set(g[sel]))],0)).mean()
     rank.append(dict(direction=name,model=model,scope=kind,n=sel.sum(),pooled=pooled,orbit_equal=balanced))
   continue
  windows=['recent6','recent18','delayed18','full']
  p=np.concatenate([np.stack([np.load(local/f'{k}_{s.fold}.npz')[q] for q in windows],1) for s in parts])[ids]
  err=(p-y[:,None,None])**2
  for yr in ['all',*np.unique(dates.astype('U4'))]:
   ix=np.ones(len(ids),bool) if yr=='all' else dates.astype('U4')==yr
   for j,m in enumerate(['ridge','tree']):
    pt,sample,n=boot(dates[ix],err[ix,:,j],True)
    for contrast,a,b in [('6_to_24',0,3),('18_to_24',1,3),('restore_freshness_18',2,1)]:
     lo,hi=ci(sample[:,a]-sample[:,b])
     info.append(dict(task=k,year=yr,model=m,contrast=contrast,n=ix.sum(),blocks=n,before=pt[a],after=pt[b],gain=pt[a]-pt[b],lo=lo,hi=hi))
    if k=='D2':
     for tag,mask in [('Dst_le_-100',y<=-100),('other',y>-100)]:
      sub=mask&ix
      if sub.any():
       t=np.sqrt(err[sub,:,j].mean(0))
       ext.append(dict(task=k,year=yr,model=m,condition=tag,n=sum(sub),days=len(set(dates[sub])),**dict(zip(windows,t)),freshness_gain=t[2]-t[1]))
    if yr=='all':
     ref=next(r for r in rd(HERE.parent/'matrix.csv') if r['task']==k)
     assert abs(float(ref[m+'_full'])-pt[3])<1e-7
   pt,sd,nb=boot(dates[ix],err[ix].reshape(ix.sum(),8),True)
   ratios=pt[::2]-pt[1::2];sims=sd[:,::2]-sd[:,1::2]
   for a,b in [(0,3),(1,3),(2,1)]:
    lo,hi=ci(sims[:,b]-sims[:,a])
    order.append(dict(task=k,year=yr,before=windows[a],after=windows[b],shift=ratios[b]-ratios[a],lo=lo,hi=hi))
   for l,w in enumerate(windows):
    z=np.sqrt(err[ix,l,:].mean(0))
    checks.append(dict(task=k,year=yr,window=w,n=ix.sum(),ridge=z[0],tree=z[1],ridge_minus_tree=z[0]-z[1]))
save('windows',info);save('order',checks);ext and save('extreme_dst',ext);rank and save('pooling',rank);save('order_shift',order)
