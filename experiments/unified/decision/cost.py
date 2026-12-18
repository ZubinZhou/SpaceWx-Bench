from protocol import *
from statistics import mean
import subprocess as sp
sys.path.insert(0,str(ex/'certify/shared'))
import local_bounds as lb
def memory():
 c=ct.c_size_t
 class mem(ct.Structure):_fields_=[('length',ct.c_uint32),('faults',ct.c_uint32),('peak',c),('ws',c),('other',c*6)]
 r=mem();r.length=ct.sizeof(r)
 assert ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1),ct.byref(r),r.length)
 return round(r.peak/1048576,2)
def measure(method):
 data=[];truth=read(ex/'unified/stability/out/methods.csv')
 samples=read(ex/'unified/stability/out/samples.csv') if method=='sample' else []
 for t in setup()[0]:
  if t.rule!='joint5':continue
  I,J=map(np.array,zip(*pairs(range(11),2)));both=(np.r_[I,J],np.r_[J,I])
  for k,us in t.metrics.items():
   g=[r for r in truth if r['period']==t.period and r['runs']=='2' and r['metric']==k]
   assert [(r['a'],r['b']) for r in g]==[(t.names[i],t.names[j]) for i,j in zip(I,J)]
   tic=timer()
   if method not in ('segment','span'):D,b=raw(t,us,11)
   gap=gaps(t)
   seeds=list(range(20261218,20261238)) if method=='sample' else [0]
   for seed in seeds:
    tic=timer() if seed else tic
    if method in ('minimum','greedy'):
     v=np.array([solve(t,D[:,:,i]-D[:,:,j],t.cap,2,method)[0]+b[i]-b[j] for i,j in zip(*both)])
    if method=='segment':v=lb.segments(t,us,both)
    if method=='span':v=lb.span(t,us,both)[-1]
    if method=='ind':
     l,h=[np.array([solve(t,s*D[:,:,i],t.cap,2)[0]+s*b[i] for i in range(11)]) for s in (1,-1)]
     v=l[both[0]]+h[both[1]]
    if method=='sample':
     y=np.zeros((10001,11),dtype='i8')
     assert lib.sample(t.n,D.shape[1],t.cap,2,gap.ctypes.data,D.ctypes.data,11,seed,10000,y.ctypes.data)==0
     y+=b
     v=(y[:,both[0]]-y[:,both[1]]).min(0)
    elapsed=timer()-tic;peak=memory()
    col='' if method=='minimum' else method+'_'
    ref=g if not seed else [x for x in samples if x['period']==t.period and x['runs']=='2' and x['metric']==k and x['B']=='10000' and int(x['seed'])==seed]
    expected=np.array([int(x[col+'low']) for x in ref]+[-int(x[col+'high']) for x in ref])
    assert np.array_equal(v,expected)
    data.append(dict(method=method,year=t.period,metric=k,seed=seed,ms=elapsed*1000,peakMiB=peak))
 Path('time_'+method+'.json').write_text(json.dumps(data))
def main():
 costs=[]
 for name in ('ind','span','segment','minimum','greedy','sample'):
  sp.run([sys.executable,'cost.py',name],check=True)
  costs.extend(json.loads(Path('time_'+name+'.json').read_text()))
  print(name,flush=True)
 with Path('out/isolated.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=costs[0]);w.writeheader();w.writerows(costs)
if __name__=='__main__':
 if len(sys.argv)>1:measure(sys.argv[1])
 else:main()
