from studyio import *
ds,parts,panels=inputs('D6');part=parts[0]
D=(part.train,part.val,part.test)
store={}
for p in D:
 for i,c in zip(p.issue,p.x[:,0]):
  date=np.datetime64(i[:10],'D').astype(int)
  assert i[10:]=='T23:00:00Z'
  assert np.isclose(store.setdefault(date,c),c,equal_nan=True)
def inputs_for(p):
 now=p.issue.astype('U10').astype('datetime64[D]').astype(int)
 dates=p.target.astype('U10').astype('datetime64[D]').astype(int)
 assert np.array_equal(24*(dates-now)-3,p.x[:,-1])
 lookup=now[:,None]-np.arange(80,-1,-1)
 assert np.all(lookup<=now[:,None])
 x=np.array([[store.get(k,np.nan) for k in row] for row in lookup])
 equal(x[:,-1],p.x[:,0])
 return x
X=[inputs_for(p) for p in D]
x0=np.nanmean(X[0][:,-1])
missing=[]
def filled(p,x,i):
 f=np.isfinite(x)
 idx=np.maximum.accumulate(np.where(f,np.arange(x.shape[1]),-1),axis=1)
 z=np.where(idx<0,x0,np.take_along_axis(x,idx,axis=1))
 missing.append(dict(split=i,n=len(f),leading_mean=int(np.any(idx<0,axis=1).sum()),current_missing=int((~f[:,-1]).sum()),all_missing=int((~f.any(1)).sum()),last_issue=max(p.issue),last_target=max(p.target)))
 assert np.isfinite(z).all()
 return z
X=[filled(p,x,i) for p,x,i in zip(D,X,['train','validation','test'])]
save('d6_support',missing)
for h in [21,45,69]:
 data={}
 for p,x,name in zip(D,X,'avt'):
  sel=p.x[:,-1]==h
  data[name]=x[sel]
  data[name+'_date']=p.target[sel]
  if name!='t':data['y'+name]=p.y[sel]
  else:
   ref=panels[str(h)]
   assert list(p.target[sel])==[a[1] for a in ref] and len(ref)==1004
 assert min(data['v_date'])>max(data['a_date']) and min(data['t_date'])>max(data['v_date'])
 np.savez(here/'work'/('F%d.npz'%h),**data)
print(missing)

