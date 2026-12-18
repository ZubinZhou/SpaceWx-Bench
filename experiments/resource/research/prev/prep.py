from pathlib import Path
import sys,os,csv,json,hashlib
import numpy as np
from datetime import date,timedelta
from functools import lru_cache
home=Path(__file__).resolve().parent
prior=home/'prior';fit=home/'fit'
sys.path[:0]=[str(prior/'src'),str(prior)]
from compare import collect,panels,aggregate
from spacewx import load_dataset
from experiments.controls.controlled import controlled_split
from collections import defaultdict
def read(f):
 with Path(f).open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def save(f,data):
 with Path(f).open('w',newline='') as h:
  w=csv.DictWriter(h,fieldnames=list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
ex=prior/'src/experiments'
reports=defaultdict(list)
for r in read(ex/'radio/data/report.csv'):
 if r['status']=='ready':reports[date.fromisoformat(r['date'])].append((r['release'],float(r['flux'])))
@lru_cache(None)
def solar(day):
 t=date.fromisoformat(day[:10])
 a=[]
 for i in range(1,28):
  vals={v for stamp,v in reports[t-timedelta(days=i)] if stamp<day[:10]+'T00:00:00Z'}
  if len(vals)==1:a.append(vals.pop())
 return np.mean(a) if len(a)>=21 else np.nan
def do_lags():
 src=(prior/'lag_control.py').read_text()
 env={'__name__':'p1'}
 exec(src[:src.index('stats=[]')].replace('Path(sys.argv[1])',"Path('prior/hist1')"),env)
 return env['P']
def get(k):
 scalar=k in ['D1','D2','D3']
 ctrl=k in ['D4','D5','KP']
 ds=load_dataset(k,fit/'local'/k if scalar else None)
 parts=[controlled_split(k)] if ctrl else list(ds.splits())
 pred=[]
 for s in parts:
  d=collect((prior/'ctrl1' if ctrl else fit/'run')/k,s,[],[])
  if scalar or k=='D6':
   for m in ['bolt','chronos2']:d[m]=np.load(prior/f'fm4/{k}_{s.fold}_{m}.npy')
  pred.append(d)
 P={m:np.concatenate([r[m] for r in pred],axis=1) for m in pred[0]}
 if k=='D6':
  for m,v in do_lags().items():P[m+'28']=v
 data=panels(k,ds,parts)
 issue=np.concatenate([part.test.issue for part in parts])
 X=np.concatenate([part.test.x for part in parts])
 return data,P,issue,X
if __name__=='__main__':
 checks=[]
 for k in ['D2','D6','D1','D3','D4','D5','KP']:
  data,P,issue,X=get(k)
  print(k,len(issue),X.shape,flush=True)
  tables=[prior/f'ctrl1/{k}/scores.csv'] if k in ['D4','D5','KP'] else [ex/'neural/results/scores.csv',prior/'fm4/scores.csv']
  if k=='D6':tables.append(prior/'hist1/lag.csv')
  for f in tables:
   for r in read(f):
    if r['task']!=k or r['span_days'] not in ['0','28']:continue
    m=r['model']+('28' if f.name=='lag.csv' else '')
    rows=data[r['panel']]
    i,orb,y=map(np.array,zip(*[(j,g,float(v)) for j,_,g,v in rows if v!='']))
    err=np.abs(P[m][:,i]-y)
    z=err if k=='D6' else err**2
    if k=='D3':z=np.stack([z[:,orb==g].mean(1) for g in set(orb)],1)
    val=z.mean(1)
    if k in ('D1','D2','D3'):val=np.sqrt(val)
    diff=abs(val.mean()-float(r['loss']))
    assert diff<1e-7 and len(i)==int(r['verified']),(k,m,diff)
    checks.append(dict(task=k,panel=r['panel'],model=m,diff=diff,n=len(i)))
  np.savez(k+'.npz',**P,issue=issue,X=X)
  Path(k+'.json').write_text(json.dumps(data,default=str))
 save('check.csv',checks)
 print('complete',len(checks),max(r['diff'] for r in checks))
