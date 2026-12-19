"""Uniform rank sampling from the actual integer feasible set plus a suffix optimization."""
from studyio import *
def counts(n,k,cuts,full):
 # (position, remaining file allowance, remaining run allowance, previous missing)
 a=np.zeros((n+1,k+1,3,2),np.int64)
 if full:a[n,0,0]=1
 else:a[n]=1
 for i in reversed(range(n)):
  for prev in (0,1):
   r=int(i in cuts or not prev)
   a[i,:,:,prev]=a[i+1,:,:,0]
   a[i,1:,r:,prev]+=a[i+1,:k,:3-r,1]
 return a
def decode(c,cuts,ranks):
 n=len(c)-1
 r=ranks.copy()
 k=np.full(len(r),c.shape[1]-1);g=np.full(len(r),2);prev=np.zeros(len(r),int)
 missing=np.empty((len(r),n),bool)
 for i in range(n):
  # Allowable completions beginning with a retained file come first.
  skip=c[i+1,k,g,0]
  take=r>=skip
  r-=take*skip
  g-=take*((prev==0)|(i in cuts))
  k-=take
  missing[:,i]=take;prev=take.astype(int)
 assert not r.any() and k.min()>=0 and g.min()>=0
 return missing
def shape(m,cuts):
 starts=m.copy();starts[:,1:]&=~m[:,:-1]
 starts[:,list(cuts)]=m[:,list(cuts)]
 return m.sum(1),starts.sum(1)
def tiny():
 for n in (5,8):
  k=4;cuts={2,4}
  all_masks=(np.arange(2**n)[:,None]&(1<<np.arange(n-1,-1,-1)))>0
  ns,gs=shape(all_masks,cuts)
  for full in [True,False]:
   a=counts(n,k,cuts,full)
   z=decode(a,cuts,np.arange(a[0,k,2,0]))
   m=all_masks[((ns==k)&(gs==2)) if full else ((ns<=k)&(gs<=2))]
   assert np.array_equal(z,m)
def bounds(x,b,k,cuts,full):
 # Optimize every contrast simultaneously. Trace an actual file list for each endpoint.
 n,S,m=x.shape
 v=np.concatenate([x,-x],axis=2)
 z=np.full((k+1,3,S,2*m),-10**8,dtype=np.int32)
 if full:z[0,0]=0
 else:z.fill(0)
 choose=np.zeros((n,*z.shape),bool)
 for i in reversed(range(n)):
  u=np.empty_like(z)
  for s in range(S):
   d=2*s%S
   a=int(i in cuts or not (s&1))
   u[:,:,s]=z[:,:,d]
   lost=z[:k,:3-a,d+1]+v[i,s]
   keep=u[1:,a:,s]
   choose[i,1:,a:,s]=lost>keep
   np.maximum(lost,keep,out=keep)
  z=u
 endpoints=np.c_[b-z[k,2,0,m:],b+z[k,2,0,:m]]
 masks=[]
 for j in range(2*m):
  r=k;g=2;s=0;mask=[]
  for i in range(n):
   bit=int(choose[i,r,g,s,j])
   if bit:
    mask.append(i);g-=int(i in cuts or not s&1);r-=1
   s=(2*s+bit)%S
  assert 0<=g<=2 and 0<=r<=k
  if full:assert g==r==0
  masks.append(tuple(mask))
 return endpoints,masks
def run(p,trials,gaps,margins):
 tiny()
 report=[];endpoints=[];designs=[];frequencies=[]
 for t in trials:
  y=t.period;n=t.n;k=n//20;cuts=set(t.cuts);direct=p.replay(t)
  coeff={met:p.raw(t,u,len(t.names)) for met,u in t.metrics.items()}
  assert list(t.names)[-3:]==['Bulletin','Combined','Always_cal']
  ij=[(12,13),(12,11)]
  pairs=[(a,b,m) for m in ['H','U'] for a,b in ij]
  diff=np.stack([coeff[m][0][:,:,i]-coeff[m][0][:,:,j] for i,j,m in pairs],2)
  base=np.array([coeff[m][1][i]-coeff[m][1][j] for i,j,m in pairs])
  def compare(mask):
   values=direct(mask)
   return np.array([values[m][a]-values[m][b] for a,b,m in pairs])
  assert np.array_equal(base,compare(()))
  for full in [False,True]:
   tag='full_two' if full else 'up_to_two'
   rng=np.random.default_rng(20261219+int(y)*2+int(full))
   way=counts(n,k,cuts,full);total=int(way[0,k,2,0])
   if not full:
    refs=read(ex/'boundary/tables/comparison.csv')
    ref,=[row for row in refs if row['group']=='services' and row['panel']=='fixed-year'+y[-2:] and row['service']=='linear']
    assert (n,2,total)==tuple(int(ref[z]) for z in ('files','runs','lists'))
   A=decode(way,cuts,rng.integers(total,size=20000))
   ns,gs=shape(A,cuts)
   assert ns.max()<=k and gs.max()<=2
   if full:assert ns.min()==k and gs.min()==2
   designs.append(dict(year=y,design=tag,n=n,cap=k,allowed_masks=total,draws=len(A),mean_files=ns.mean(),mean_runs=gs.mean(),sha256=hashlib.sha256(A.tobytes()).hexdigest()))
   limits,paths=bounds(diff,base,k,cuts,full)
   simulated=gaps.replay_fast(A,(diff,base))
   for idx in np.linspace(0,len(A)-1,20,dtype=int):
    v=compare(tuple(map(int,np.flatnonzero(A[idx]))))
    np.testing.assert_array_equal(v,simulated[idx])
   for idx,(i,j,m) in enumerate(pairs):
    a,b=t.names[i],t.names[j]
    ref,=[r for r in margins if (r['task'],r['year'],r['fit'],r['metric'],r['a'],r['b'])==('R1',y,'pooled',m,a,b)]
    assert base[idx]==int(ref['intact'])
    if not full:np.testing.assert_array_equal(limits[idx],[int(ref['exact_low']),int(ref['exact_high'])])
    row=dict(year=y,design=tag,baseline=b,metric=m)
    for sign,offset in enumerate([len(pairs),0]):
     path=paths[idx+offset]
     assert limits[idx,sign]==compare(path)[idx]
     mm=np.zeros((1,n),bool);mm[0,list(path)]=True
     count,runs=shape(mm,cuts)
     assert count[0]<=k and runs[0]<=2
     if full:assert count[0]==k and runs[0]==2
     endpoints.append(dict(**row,endpoint=['low','high'][sign],value=limits[idx,sign],files=len(path),runs=runs[0],ids=' '.join(map(str,path))))
    v=simulated[:,idx]
    lo,hi=limits[idx]
    assert lo<=v.min()<=v.max()<=hi
    q=np.quantile(v,[.05,.95],method='inverted_cdf')
    pos=np.mean(v>0)
    report.append(dict(**row,intact=base[idx],low=lo,high=hi,mean=v.mean(),p05=q[0],p95=q[1],min_sample=v.min(),max_sample=v.max(),positive=pos,tie=np.mean(v==0),negative=np.mean(v<0),se_positive=np.sqrt(pos*(1-pos)/len(A)),n_low=np.sum(v==lo),n_high=np.sum(v==hi)))
    for value,num in zip(*np.unique(v,return_counts=True)):
     frequencies.append(dict(**row,value=value,count=num))
    print(y,tag,b,m,total,lo,hi,q,pos,np.mean(v<0),flush=True)
 save('r1_design',designs);save('r1_stress',report);save('r1_endpoints',endpoints);save('r1_frequency',frequencies)
 print('Checked 32 endpoints and 80 direct replays; small calendars enumerated exactly.')

