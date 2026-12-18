from pathlib import Path
import csv
here=Path.cwd()
prev=here/'prior'
exec((prev/'foundation.py').read_text().split('stats=[]; meta=[]')[0])
ds=load_dataset('D6')
s=ds.split()
d=collect(fit/'run'/'D6',s,[],[])
with (prev/'demo/T3/queries.csv').open() as f:rows=list(csv.DictReader(f))
xx=np.array([[float(r['current']),float(r['forecast']),float(r['prior'] or 'nan'),np.nan,int(r['lead_h'])] for r in rows])
X=np.vstack([s.test.x,xx])
steps=X[:,4].astype(int)//24+1
valid=np.isfinite(X[:,0])
N=len(s.test)
for name in models:
 y=np.r_[d['rule'][0],np.zeros(len(rows))]
 for h in [1,2,3]:
  ids=np.where(valid&(steps==h))[0]
  x=np.full((len(ids),h+1),np.nan)
  x[:,0]=X[ids,2]
  x[:,-1]=X[ids,0]
  key,inv=np.unique(np.nan_to_num(x,nan=-999.),axis=0,return_inverse=True)
  key[key==-999.]=np.nan
  result=np.concatenate([forecast(name,key[j:j+64],3) for j in range(0,len(key),64)])
  for i in (0,len(key)-1):np.testing.assert_allclose(result[i],forecast(name,key[i:i+1],3)[0],atol=.001)
  y[ids]=result[inv.reshape(-1),h-1]
  print(name,h,len(ids),len(key),flush=True)
 assert np.isfinite(y).all()
 old=np.r_[np.load(prev/'fm4'/('D6_fixed_'+name+'.npy'))[0],[float(r['p']) for r in csv.DictReader(open(prev/'radio1'/(name+'.csv')))]]
 print('change',name,[float(np.max(abs(y[steps==h]-old[steps==h]))) for h in (1,2,3)])
 np.testing.assert_allclose(y[steps==1],old[steps==1],atol=.001)
 np.save(out/(name+'.npy'),y[:N][None,:])
 d[name]=y[:N][None,:]
 with (out/(name+'.csv')).open('x',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['id','p'])
  for r,a in zip(rows,y[N:]):w.writerow([r['id'],float(a)])
stats=[]
for panel,items in sorted(panels('D6',ds,[s]).items()):
 stats.extend(dict(task='D6',panel=panel,**r) for r in aggregate('D6',items,{m:d[m] for m in ['classic','bolt','chronos2']}))
write(out/'scores.csv',stats)
print('complete')
