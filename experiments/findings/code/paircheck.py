from pathlib import Path
import sys,os,csv
import numpy as np
E=Path(os.environ['REP'])/'experiments'
sys.path.insert(0,str(E/'certify/options'))
import d6 as d
# Rebuild direct and linked losses using file keys. Compare windows via prefix sums.
import tempfile
with tempfile.TemporaryDirectory() as dr:pred=d.fit(Path(dr))
data=d.issue('D6');qs=list(d.radio_queries(data))
for j,r in enumerate(data[2]):
 for key,lut in pred.items():r[-1][key]=[lut[q['id']] for q in qs[2*j:2*j+2]]+[100.]
pan=d.Panel('D6',data);names=list(d.RADIO)+list(pred)
cal=[r for r in d.read(E/'certify/options/tables/d6/calendar.csv') if r['period']=='pooled']
idx={v['file']:i for i,v in enumerate(cal)}
n=len(idx);loss=np.zeros((n,7),dtype=np.int64);reserve=loss.copy()
lag=np.zeros((n,3,7),dtype=np.int64);links=np.zeros((n,3),int)
for date,target,h,(f,g),_,models in pan.rows:
 i=idx[f]
 e=np.array([[round(abs(v-pan.obs[target])*1.e7) for v in models[key]] for key in names])
 loss[i]+=e[:,0];reserve[i]+=e[:,2]
 if g in idx:
  j=idx[g];assert 0<=i-j-1<3
  lag[j,i-j-1]+=e[:,1]-e[:,0];links[j,i-j-1]+=1
prefix=np.vstack([np.zeros((1,7),int),(reserve-loss).cumsum(0)])
def starts(L):
 return [s for s in range(n-L+1) if np.all(np.diff(t[s:s+L])==1)]
t=np.array([v['slot'][:10] for v in cal],dtype='datetime64[D]').astype(int)
def windows(k,l):
 if not l:
  x=np.array(starts(k));yield x,x+k,np.full_like(x,n),np.full_like(x,n);return
 for a,b in [(k,l),(l,k)]:
  s,u=np.meshgrid(starts(a),starts(b))
  take=(s+a<=u)&(t[u]>t[s+a-1]+1)
  yield s[take],s[take]+a,u[take],u[take]+b
res=[]
for key,k,l in [('single',1,0),('49',49,0),('24+25',24,25)]:
 check=[q for q in d.read('links.csv') if q['family']==key]
 cnt=flip=leader=ties=invalid=0;total=np.zeros(7)
 for A,B,C,D in windows(k,l):
  row=loss.sum(0)+prefix[B]-prefix[A]+prefix[D]-prefix[C]
  full=row.copy()
  for u,v in [(A,B),(C,D)]:
   for h in range(1,4):
    for offset in range(1,h+1):
     j=v-offset;i=j+h
     ok=(j>=u)&((i<A)|(i>=B))&((i<C)|(i>=D))
     full[ok]+=lag[j[ok],h-1]
     invalid+=int(links[j[ok],h-1].sum())
  cnt+=len(A)
  total+=abs(row-full).sum(0)
  ties+=int((((row==row.min(1)[:,None]).sum(1)>1)|((full==full.min(1)[:,None]).sum(1)>1)).sum())
  leader+=int((row.argmin(1)!=full.argmin(1)).sum())
  anyflip=np.zeros(len(row),bool)
  for x,y in zip(*np.triu_indices(7,1)):
   anyflip|=np.sign(row[:,x]-row[:,y])*np.sign(full[:,x]-full[:,y])<0
  flip+=int(anyflip.sum())
 assert [cnt,flip,leader]==[int(check[0][k0]) for k0 in ['scenarios','any_reversals','top_changes']]
 assert abs(invalid/cnt-float(check[0]['lag_mean']))<1.e-9
 np.testing.assert_allclose(total/cnt/2943/1.e7,[float(q['mean_abs']) for q in check])
 res.append(dict(family=key,total=cnt,reversals=flip,top_changes=leader,top_ties=ties,invalid=invalid))
 print(res[-1],flush=True)
with open('replay_check.csv','w',newline='') as f:
 w=csv.DictWriter(f,list(res[0]));w.writeheader();w.writerows(res)
