from pathlib import Path
import sys,os,itertools,tempfile
import numpy as np
E=Path(os.environ['REP'])/'experiments'
sys.path.insert(0,str(E/'certify/options'))
import d6 as d
with tempfile.TemporaryDirectory() as dr:
 out=Path(dr);pred=d.fit(out)
 t,_=d.calendar('pooled',pred)
tab=[r for r in d.read(E/'certify/options/tables/d6/pairs.csv') if r['period']=='pooled']
assert all(r['calendar']==t.calendar for r in tab)
names=t.names; den=t.den
files,slots,rows=d.issue('D6')
queries=list(d.radio_queries((files,slots,rows)))
for pos,r in enumerate(rows):
 for key,ps in pred.items():r[-1][key]=[ps[queries[2*pos+k]['id']] for k in range(2)]+[100.]
pan=d.Panel('D6',(files,slots,rows))
ix={k:i for i,k in enumerate(t.files)}
a=np.array([ix[r[3][0]] for r in rows])
b=np.array([ix.get(r[3][1],-1) for r in rows])
n=t.n
assert n==981 and len(a)==2943
P=np.array([[r[-1][key] for key in names] for r in rows])
Y=np.array([pan.obs[r[1]] for r in rows])
loss=np.rint(np.abs(P-Y[:,None,None])*1e7).astype('int64')
base=loss[:,:,0].sum(0)
for r in tab:
 assert int(r['intact'])==base[names.index(r['b'])]-base[names.index(r['a'])]
for j,name in enumerate(names):
 print(name,base[j]/den,'lag dependency',sum(P[:,j,0]!=P[:,j,1]))
def direct(mask):
 lost=np.isin(a,mask);bad=np.isin(b,mask)&~lost
 raw=base+(loss[lost,:,2]-loss[lost,:,0]).sum(0)
 full=raw+(loss[bad,:,1]-loss[bad,:,0]).sum(0)
 hard=raw+(loss[bad,:,2]-loss[bad,:,0]).sum(0)
 assert list(-full)==[t.direct(mask)[key][0] for key in names] if len(mask)==0 else True
 return raw,hard,full,bad
def spans(k):
 return [(i,i+k) for i in range(n-k+1) if not any(i<j<i+k for j in t.cuts)]
from functools import lru_cache
@lru_cache(None)
def sub(i,j):
 mask=np.arange(i,j)
 raw,hard,full,bad=direct(mask)
 return np.r_[raw-base,hard-base,full-base,bad.sum(),(P[bad,:,0]!=P[bad,:,1]).sum(0)]
width=len(names);i,j=np.triu_indices(width,1)
metrics=[];pairs=[];witness=[];L=width
def family(label,sp):
 print(label,len(sp),flush=True)
 res=np.array([sub(*r) if len(r)==2 else sub(*r[:2])+sub(*r[2:]) for r in sp])
 bad=res[:,3*L];changed=res[:,3*L+1:]
 def ids(u):
  r=sp[u];return tuple(v for k in range(0,len(r),2) for v in range(r[k],r[k+1]))
 # Check boundary overlap corrections even when calendar cuts interrupt the sequence.
 if len(sp[0])==4:
  assert np.max((a-b)[b>=0])<=3
  for u,(l,r,x,y) in enumerate(sp):
   if x-r>=3:continue
   raw,hard,full,bm=direct(ids(u))
   res[u]=np.r_[raw-base,hard-base,full-base,bm.sum(),(P[bm,:,0]!=P[bm,:,1]).sum(0)]
 raw,hard,full=np.split(res[:,:3*L]+np.tile(base,3),3,axis=1)
 margin=lambda v:v[:,j]-v[:,i]
 diff=margin(raw)*1.0*np.sign(margin(full))<0
 print('bad refs min/mean/max/any',min(bad),bad.mean(),max(bad),sum(bad>0),'reversals',diff.any(1).sum(),diff.sum(),flush=True)
 for k,key in enumerate(names):
  z=(full[:,k]-raw[:,k])/den
  metrics.append(dict(family=label,scenarios=len(sp),model=key,lag_mean=bad.mean(),lag_min=bad.min(),lag_max=bad.max(),exposed=sum(bad>0),changed_mean=changed[:,k].mean(),changed_max=changed[:,k].max(),intact=base[k]/den,row_mae=raw[:,k].mean()/den,terminal_mae=hard[:,k].mean()/den,linked_mae=full[:,k].mean()/den,signed=z.mean(),mean_abs=abs(z).mean(),min=z.min(),max=z.max(),top_changes=(raw.argmin(1)!=full.argmin(1)).sum(),any_reversals=diff.any(1).sum()))
 for k,(c,h) in enumerate(zip(i,j)):
  flip=diff[:,k]; z=(margin(full)[:,k]-margin(raw)[:,k])/den
  pairs.append(dict(family=label,a=names[c],b=names[h],reversals=sum(flip),ties_changed=sum((margin(full)[:,k]==0)!=(margin(raw)[:,k]==0)),min=z.min(),max=z.max()))
  if flip.any() or k==0:
   u=int(np.argmax(np.where(flip,abs(z),-1))) if flip.any() else int(abs(z).argmax())
   mask=ids(u); ref=direct(mask)
   for idx,v in enumerate([raw,hard,full]):np.testing.assert_array_equal(v[u],ref[idx])
   lookup=t.direct(mask)
   assert np.array_equal(-full[u],[lookup[key][0] for key in names])
   witness.append(dict(family=label,a=names[c],b=names[h],ids=' '.join(map(str,mask)),bad=int(bad[u]),row=margin(raw)[u,k]/den,linked=margin(full)[u,k]/den))
family('single',spans(1));family('49',spans(49))
family('24+25',[u+v for a0,b0 in [(24,25),(25,24)] for u in spans(a0) for v in spans(b0) if v[0]>u[1] or (v[0]==u[1] and v[0] in t.cuts)])
for key,data in [('links',metrics),('link_pairs',pairs),('witness',witness)]:
 with open(key+'.csv','w',newline='') as f:
  import csv
  w=csv.DictWriter(f,list(data[0]));w.writeheader();w.writerows(data)
print('done',t.calendar)
