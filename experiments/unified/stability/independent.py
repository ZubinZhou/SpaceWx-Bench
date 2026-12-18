from grid import *
from reverse import back
idx={tuple(x[k] for k in ('year','group','credit','runs','cost','a','b')):x for x in read(out/'grid.csv')}
assert len(idx)==5280
for t in kp():
 m=len(t.names);neg=scoring(t,True)[1]
 for join,first in it.product([0,7],[False,True]):
  a=rs.alerts(t,np.array(t.q),join,first)
  for cost in [0,48,24,96]:
   units=a.units if not cost else [Obj(keys=u.keys,label=u.label,v=u.v*cost) for u in a.units]+neg
   for rmax in [4,0]:
    arr=back(a,units,rmax,t.cap)
    for r in ([2,4] if rmax else [0]):
     v=arr[:r+1].min((0,1));M=v[2*m:].reshape(m,m)
     for i,j in pairs(range(m),2):
      x=idx.pop((a.period,'24' if join else '3','first' if first else 'any',str(r or 'free'),str(cost),a.names[i],a.names[j]))
      assert [int(x[k]) for k in ['low','high','solo_low','solo_high']]==[M[i,j],-M[j,i],v[i]+v[m+j],-v[j]-v[m+i]]
   print(a.period,join,first,cost,len(idx))
assert not idx
