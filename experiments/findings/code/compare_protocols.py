from pathlib import Path
import os,sys,itertools,hashlib
out=Path.cwd();H=out.parent/'archive'
sys.path.insert(0,str(H));os.chdir(H)
from outage import p,rs,tasks,np,rd,wr,joint,tables,ar,kp_stress
E=Path(os.environ['EXPERIMENTS'])
old=rd(H/'roster.csv')
lookup={(r['year'],r['metric'],r['a'],r['b']):r for r in old if r['mode']=='standard' and r['family']=='default' and r['notice']=='12'}
def put(file,items):wr(out/(file+'.csv'),items)
def cuts(v):
 neg=v.y[:v.t]==0; n=int(neg.sum());cap=n//20
 scores=v.p[:,0].reshape(2,v.t,v.m)[:,neg]
 ref=tasks.joint_cut(v)
 result={key:np.empty_like(ref) for key in ['separate5','separate2.5','joint5','favor24','favor48']}
 for j,name in enumerate(v.models):
  a=scores[:,:,j];q=np.sort(a,axis=1)[:,::-1]
  y=(a>ref[:,j,None]).any(0).sum()
  ok=np.where((a[:,None,:]>q[:,:cap+1,None]).any(0).sum(1)<=cap)[0]
  result['joint5'][:,j]=q[:,max(ok)]
  result['separate5'][:,j]=q[:,cap];result['separate2.5'][:,j]=q[:,n//40]
  thresholds=[np.unique(a[:cap+1])[::-1] for a in q]
  f,g=[x>t[:,None] for x,t in zip(a,thresholds)]
  A=f.sum(1)[:,None];B=g.sum(1)[None,:]
  union=A+B-f.astype('i4')@g.T.astype('i4')
  live=np.where(union<=cap)
  for key,u in [('favor24',2),('favor48',1)]:
   def rank(ij):
    i,k=ij;h=int(A[i,0]);l=int(B[0,k])
    return (abs(int(union[i,k])-int(y)),abs(h/max(h+l,1)-u/3),h+l,i,k)
   i,k=min(zip(*live),key=rank)
   result[key][:,j]=thresholds[0][i],thresholds[1][k]
  for label,qq in result.items():
   z=a>qq[:,j,None];l,h=z.sum(1)
   cal.append(dict(rule=label,name=name,n=n,q24=qq[0,j],q48=qq[1,j],n24=l,n48=h,union=z.any(0).sum(),joint_target=y,share24=l/(l+h)))
 assert np.array_equal(ref,result['joint5'])
 return result
def solve(t,tag,pct,metric,D,base,check):
 budget=t.n*pct//100;den=t.den
 for i,j in itertools.combinations(range(len(t.names)),2):
  a,b=t.names[i],t.names[j]
  init=int(base[i]-base[j]);Q=D[:,:,i]-D[:,:,j]
  ends=[]
  for sg in (1,-1):
   y,m=p.solve(t,sg*Q,budget,2)
   z=check(m)
   assert init+sg*y==int(z[i]-z[j]),(metric,tag,a,b,m)
   ends.extend([init+sg*y,p.ids(m)])
  lo,lids,hi,hids=ends;assert lo<=init<=hi
  if t.task=='KP' and tag=='joint5' and pct==5 and metric in ('H','U24','U48','U96'):
   ref=lookup[t.period,metric,a,b]
   assert [int(ref[k]) for k in ['intact','low','high']]==[init,lo,hi]
  pairs.append(dict(task={'KP':'R1','D5':'R2','D6':'R3'}[t.task],year=t.period,rule=tag,pct=pct,runs=2,metric=metric,a=a,b=b,den=den,intact=init,low=lo,high=hi,sign=int(lo>0)-int(hi<0),low_ids=lids,high_ids=hids))
 print(t.task,t.period,tag,pct,metric,len(pairs),flush=True)
def run():
 ds=p.panels();qmap=cuts(ds[0]);put('calibration',cal)
 for orig,d in zip(tasks.kp(),ds[1:]):
  assert np.array_equal(orig.events.st.d.ids,d.ids)
  orig.events.st.d=d;orig.names=d.models
  for tag,q in qmap.items():
   t=rs.alerts(orig,q,0,False)
   play=joint(t);ref=play(())
   index,g=ar.calendar(t,t.period[-2:]);mask=tuple(sorted(index[k] for k in g))
   for what,m in [('intact',()),('archive',mask)]:
    z=play(m)
    for j,name in enumerate(t.names):
     perf.append(dict(year=t.period,rule=tag,scenario=what,name=name,hits=z[12][j],false=z['F'][j],utility=48*z[12][j]-z['F'][j],nneg=sum(d.y[:d.t]==0)))
   (B,h),(N,f)=tables(t,True,12)
   sz=max(B.shape[1],N.shape[1]);B,N=[np.tile(x,(1,sz//x.shape[1],1)) for x in (B,N)]
   assert np.array_equal(h,ref[12]) and np.array_equal(-f,ref['F'])
   for pct in ([5,1,10] if tag=='joint5' else [5]):
    for c in ([0,12,24,48,96,192] if tag=='joint5' and pct==5 else [0,48]):
     def check(m):return play(m)[12] if not c else c*play(m)[12]-play(m)['F']
     solve(t,tag,pct,'U'+str(c) if c else 'H',c*B+N if c else B,c*h+f if c else h,check)
   play.cache_clear()
   put('pairs',pairs);put('services',perf)
 tests,_,_,_=p.setup()
 for t in tests:
  if t.task=='KP' or t.rule!='original':continue
  replay=p.replay(t)
  key='H' if t.task=='D5' else 'negMAE'
  D,base=p.raw(t,t.metrics[key],len(t.names))
  for pct in [1,5,10]:solve(t,'original',pct,key,D,base,lambda m:replay(m)[key])
 put('pairs',pairs)
cal=[];pairs=[];perf=[]
if __name__=='__main__':run()
