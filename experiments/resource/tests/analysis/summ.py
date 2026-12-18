import csv,numpy as np,datetime as dt
from collections import defaultdict
def read(f):return list(csv.DictReader(open(f)))
full={r['issue_utc'][:10] for r in read('prev/prior/demo/T3/queries.csv')}
assert len(full)==981
D=defaultdict(dict)
for r in read('abl.csv'):
 k,h,d,L,m=[r[x] for x in ['task','lead','date','length','model']]
 if k=='D6' and d not in full:continue
 D[k,L,h].setdefault(m,[]).append((d,abs(float(r['truth'])-float(r['pred']))**(1 if k=='D6' else 2)))
out=[]
for (k,L,h),q in list(D.items()):
 if k=='D6':
  for m in q:D[k,L,'pool'].setdefault(m,[]).extend(q[m])
for (k,L,h),q in D.items():
 ref='0' if k=='D6' else 'bulletin'
 for name,f in q.items():
  if name==ref:continue
  dates,y=zip(*q[ref]);ds,z=zip(*f);assert ds==dates
  y,z=map(np.array,[y,z])
  d=np.array(dates,dtype='datetime64[D]');idx=(d-d.min()).astype(int);n=idx.max()+1
  years=d.astype('datetime64[Y]').astype(int)+1970
  for yr in [0]+sorted(set(years)) if k=='KP' else [0]:
   g=years==yr if yr else years>0
   T=np.bincount(idx,weights=(y-z)*g);N=np.bincount(idx,weights=g)
   a=np.random.default_rng(20261218).integers(n,size=(999,(n+26)//27))
   j=((a[:,:,None]+np.arange(27))%n).reshape(999,-1)[:,:n]
   lo,hi=np.quantile(T[j].sum(1)/N[j].sum(1),[.025,.975])
   out.append(dict(task=k,lag=L,lead=h,year=yr,against=ref,model=name,n=sum(g),base=y[g].mean(),score=z[g].mean(),gain=T.sum()/N.sum(),lo=lo,hi=hi))
with open('summary.csv','w') as f:
 w=csv.DictWriter(f,out[0]);w.writeheader();w.writerows(out)
