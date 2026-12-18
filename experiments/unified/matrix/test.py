from protocol import *
from greedy import greedy
# Micro-calendars. Check exact, sampler support, tie-breaking, legal gaps and the search path.
rng=np.random.default_rng(1843)
def cost(D,L):
 return sum(D[i,sum(1<<(i-j-1)for j in L if j<i and 1<<(i-j-1)<D.shape[1])] for i in L)
def count(t,L):return len(kp_stress.shape(L,t))
def brute_greedy(t,D,K,R):
 L=()
 for _ in range(R or K):
  a=[]
  for i in range(t.n):
   for j in range(i,min(t.n,i+K-len(L))):
    if j in L or (j!=i and j in t.cuts):break
    trial=tuple(sorted(L+tuple(range(i,j+1))))
    a.append((cost(D,trial),j-i+1,i,trial))
  if not a or min(a)[0]>=cost(D,L):break
  L=min(a)[3]
 return (cost(D,L),L)
for it0 in range(90):
 n=int(rng.integers(5,11));K=int(rng.integers(1,5))
 R=int(rng.integers(0,K+1));S=2**int(rng.integers(1,5))
 t=Obj(n=n,cuts=[i for i in range(1,n) if rng.random()<.22])
 D=rng.integers(-5,6,size=(n,S),dtype='i8')
 valid=[m for k in range(K+1) for m in it.combinations(range(n),k) if not R or count(t,m)<=R]
 v,M=solve(t,D,K,R)
 assert v==cost(D,M)==min(cost(D,L)for L in valid)
 assert solve(t,D,K,R,'greedy')==brute_greedy(t,D,K,R)
print('90 exact/greedy micro-calendars passed')
for R in (0,2,4):
 t=Obj(n=32,cuts=[12,24]);n=t.n;K=5;S=8;gap=gaps(t)
 table=rng.integers(-20,21,size=(n,S,2),dtype='i8');table[:,:,1]=(1<<np.arange(n))[:,None]
 out=np.zeros((500,2),dtype='i8')
 assert not lib.sample(n,S,K,R,gap.ctypes.data,table.ctypes.data,2,1234,len(out),out.ctypes.data)
 for x,b in out:
  m=tuple(j for j in range(n) if b>>j&1)
  assert 0<len(m)<=K and (not R or count(t,m)<=R) and cost(table[:,:,0],m)==x
print('1500 sample replays passed')
v=read('out/methods.csv');ref=read(ex/'certify/tables/budgets.csv');n=0
for t in tasks.kp():
 for r in ref:
  if r['period']!=t.period or int(r['cap'])!=t.cap:continue
  x,=[x for x in v if x['task']=='KP' and x['metric']=='H' and x['period']==t.period and x['runs']=='2' and {x['a'],x['b']}=={r['a'],r['b']}]
  assert int(r['greedy'])==(int(x['greedy_low']) if r['a']==x['a'] else -int(x['greedy_high'])),(x,r)
  n+=1
assert n==30
print('30 archived greedy margins matched')
for r in read('out/summary.csv'):
 if r['task']=='D6':assert r['lead']==r['strict'] and r['keep']==r['lead_keep']
print('D6 same directions and lists confirmed')
