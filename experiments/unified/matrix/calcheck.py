from protocol import *
v=panels()[0];a=read('out/alarm.csv')
for x in a:
 if x['period']!='2024':continue
 if x['task']=='KP':
  j=v.models.index(x['model']);z=v.p[:,0,j].reshape(2,-1)[:,v.y[:v.t]==0]
  q=np.array([float(x[h]) for h in ('q24','q48')])
  n=int(x['val_budget']);k=int(x['val_index'])
  order=np.sort(z,axis=1)[:,::-1]
  assert np.array_equal(q,order[:,k])
  assert (z>q[:,None]).any(0).sum()==int(x['union'])
  if x['protocol']=='original':assert k==n
  else:
   # Smallest order index admitting either lead for each negative bin under strict >.
   rank=np.minimum(*[len(y)-np.searchsorted(np.sort(y),y,side='left') for y in z])
   assert k==np.sort(rank)[n]-1 and int(x['union'])<=n
 else:
  rows=flare.source()['panels']['val']
  h=2 if x['protocol']=='early24' else 3
  score=[flare.options(day,set(),4)[:h,flare.NAMES.index(x['model'])].max() for day in rows.values() if day['y']==0]
  assert sorted(score,reverse=True)[int(x['val_budget'])]==float(x['q24'])
assert len([x for x in a if x['period']=='2024'])==60
print('60 validation budget checks passed')
