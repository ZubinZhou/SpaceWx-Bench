from protocol import *
# Right-to-left scan of untransformed local truth tables. No forward coefficients, no traceback.
def back(t,units,R,cap):
 m=len(t.names);M=m*m+2*m
 lo=[[] for i in range(t.n)];live=[1<<i for i in range(t.n)]
 const=np.zeros(m,dtype='i8')
 for u in units:
  if not u.keys:
   const+=u.v[0];continue
  lo[u.keys[0]].append(u)
  for j in range(u.keys[0]+1,u.keys[-1]+1):
   live[j]|=sum(1<<k for k in u.keys if k>=j)
 def vector(a):return np.concatenate([a,-a,(a[:,None]-a[None,:]).flatten()])
 dp={0:np.full((R+1,cap+1,M),2**58,dtype='i8')};dp[0][0,0]=vector(const)
 for i in reversed(range(t.n)):
  tmp={}
  for prev,f in dp.items():
   for x in (0,1):
    new=prev|(x<<i);state=new&live[i]
    run=int(bool(R) and x and (i+1 in t.cuts or not ((prev>>(i+1))&1)))
    if state not in tmp:tmp[state]=np.full_like(f,2**58)
    v=f[:R+1-run,:cap+1-x]
    if lo[i]:
     a=sum(u.v[sum(((new>>k)&1)<<o for o,k in enumerate(u.keys))] for u in lo[i])
     v=v+vector(a)
    dest=tmp[state][run:,x:]
    np.minimum(dest,v,out=dest)
  dp=tmp
 return np.minimum.reduce(list(dp.values()))
def run():
 tests,_,_,_=setup()
 out=[]
 for t in tests:
  m=len(t.names)
  for k,u in t.metrics.items():
   for free in [False,True]:
    combos=[j for j in jobs(t) if j[2]>=0 and (j[2]==0)==free]
    if not combos:continue
    arr=back(t,u,max(z[2] for z in combos),max(z[1] for z in combos))
    for pct,K,R in combos:
     v=arr[:R+1,:K+1].min((0,1))
     a=v[2*m:].reshape(m,m)
     for i,j in pairs(range(m),2):
      out.append(dict(**header(t),metric=k,pct=pct,runs=R or 'free',a=t.names[i],b=t.names[j],low=a[i,j],high=-a[j,i],solo_low=v[i]+v[m+j],solo_high=-v[j]-v[m+i]))
   print(t.task,t.period,t.rule,k,len(out),flush=True)
 save('reverse.csv',out)
if __name__=='__main__':run()
