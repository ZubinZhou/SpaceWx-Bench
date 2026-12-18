import csv,numpy as np
D={}
full={r['issue_utc'][:10] for r in csv.DictReader(open('prev/prior/demo/T3/queries.csv'))}
for r in csv.DictReader(open('abl.csv')):
 if r['task']!='D6' or r['model']=='rotation' or r['date'] not in full:continue
 k=(r['date'],r['lead'])
 D.setdefault(k,{})[r['length'],r['model']]=abs(float(r['truth'])-float(r['pred']))
assert len(D)==2943 and all(len(x)==6 for x in D.values())
d=np.array([k[0] for k in D],dtype='datetime64[D]');idx=(d-d.min()).astype(int);n=idx.max()+1
def gain(L):
 return np.array([v[L,'0']-v[L,'1'] for v in D.values()])
e=gain('0')-gain('27')
for yr in (2024,2025,2026):
 j=np.maximum(2024,d.astype('datetime64[Y]').astype(int)+1970)==yr
 print(yr,sum(j)//3,*(gain(L)[j].mean() for L in ('0','7','27')),e[j].mean())
for b in (7,27,54):
 a=np.random.default_rng(20261218+b+n*100).integers(n,size=(999,(n+b-1)//b))
 j=((a[:,:,None]+np.arange(b))%n).reshape(999,-1)[:,:n]
 def boot(x):return np.bincount(idx,weights=x)[j].sum(1)/np.bincount(idx)[j].sum(1)
 print(b,e.mean(),np.quantile(boot(e),[.025,.975]),np.quantile(boot(gain('27')),[.025,.975]))
