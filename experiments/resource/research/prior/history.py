"""D6 only: restore at most 28 issued daily values from earlier development test calls."""
from pathlib import Path
exec(Path(__file__).with_name('foundation.py').read_text().split('stats=[]; meta=[]')[0])
from datetime import datetime,timedelta
k='D6'
ds=load_dataset(k)
s=ds.split()
P=collect(fit/'run'/k,s,[],[])
d={}
for issue,row in zip(s.test.issue,s.test.x):
 t=datetime.fromisoformat(str(issue)[:19])
 if t in d:assert np.isclose(d[t],row[0],equal_nan=True)
 d[t]=row[0]
ts=sorted(t for t in d if np.isfinite(d[t]))
x=np.array([[d.get(t-timedelta(days=i),np.nan) for i in range(27,-1,-1)] for t in ts])
print(len(d),len(ts),np.isfinite(x).sum(1).mean())
for name in models:
 a=np.concatenate([forecast(name,x[j:j+64],3) for j in range(0,len(x),64)])
 np.testing.assert_allclose(a[-1],forecast(name,x[-1:],3)[0],atol=.001)
 lookup=dict(zip(ts,a))
 y=P['rule'].copy()
 for i,(issue,row) in enumerate(zip(s.test.issue,s.test.x)):
  if np.isfinite(row[0]):y[0,i]=lookup[datetime.fromisoformat(str(issue)[:19])][int(row[4])//24]
 assert np.isfinite(y).all()
 P[name]=y
 np.save(out/(name+'.npy'),y)
stats=[]
for panel,rows in sorted(panels(k,ds,[s]).items()):
 stats.extend(dict(task=k,panel=panel,**r) for r in aggregate(k,rows,{m:P[m] for m in ('classic','rule','bolt','chronos2')}))
write(out/'history.csv',stats)
print('complete')
