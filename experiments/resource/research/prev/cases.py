from datetime import datetime
from prep import *
from itertools import chain
out=Path(sys.argv[1]).resolve();out.mkdir()
os.chdir(prior/'a4')
os.environ['EXPERIMENTS']=str(ex)
sys.path.insert(0,str(prior/'a4'))
from panels3 import kp,flare_days,tasks
from protocol import raw,solve
from copy import copy
summary=[];changed=[];ranges=[];episodes=[]
def value(a,lost):
 return a.v[sum(1<<bit for bit,k in enumerate(a.keys) if k in lost)]
def report(t,units,i,j,name,norm):
 if not units:return
 obj=copy(t);obj.names=[t.names[i],t.names[j]]
 U=[tasks.unit(a.keys,a.v[:,[i,j]],a.label) for a in units]
 D,base=raw(obj,U,2)
 def run(a,b):
  v,mask=solve(t,D[:,:,a]-D[:,:,b],t.cap,2)
  y=v+base[a]-base[b]
  scores=sum(value(x,set(mask)) for x in U)
  assert scores[a]-scores[b]==y
  return y/norm,' '.join(map(str,mask))
 lo,ids=run(0,1);hi,jds=run(1,0)
 ranges.append(dict(task=t.code,period=t.period,metric=name,n=len(U),a=obj.names[0],b=obj.names[1],intact=(base[0]-base[1])/norm,low=lo,high=-hi,low_files=ids,high_files=jds))
for t in chain(kp(),flare_days()):
 iskp=t.code=='T1'
 H=t.metrics['H'][0];F=t.metrics['minusF'][0]
 strong=[int(z>=21) for z in t.events.peak] if iskp else [1]*len(H)
 assert len(strong)==len(H)
 if iskp:assert sum(strong)==(6 if t.period=='2025' else 4)
 focus=[a for a,g in zip(H,strong) if g]
 other=[a for a,g in zip(H,strong) if not g]
 assert np.array_equal(sum(value(a,set()) for a in H),t.calc(())['H'])
 assert np.array_equal(sum(value(a,set()) for a in F),t.calc(())['minusF'])
 pre=[datetime.fromisoformat(a.label[:19]) for a in focus]
 stress={k for k,(d,_) in enumerate(t.rules['files']) if any(timedelta(hours=24)<x-datetime.fromisoformat(d[:19])<=timedelta(hours=48) for x in pre)}
 ref='linear' if iskp else 'latest';j=t.names.index(ref)
 for i,m in enumerate(t.names[:t.core]):
  if i!=j:
   report(t,focus,i,j,'strong_hits' if iskp else 'X_hits',1)
   report(t,other,i,j,'other_hits',1)
  for a in focus:
   episodes.append(dict(task=t.code,year=t.period,target=a.label,model=m,hit=value(a,set())[i],archive_hit=value(a,set(t.obs))[i],stress_hit=value(a,stress)[i]))
  for mode,mask in [('intact',set()),('archive',set(t.obs)),('pre_event',stress)]:
   total=t.calc(tuple(sorted(mask)));h=sum(value(a,mask)[i] for a in focus)
   summary.append(dict(task=t.code,year=t.period,model=m,scenario=mode,files=len(mask),events=len(H),extremes=len(focus),hits=total['H'][i],strong=h,other=total['H'][i]-h,false_hours_or_days=-total['minusF'][i]))
  for a in focus:
   for k in a.keys:
    h0=value(a,set())[i];h1=value(a,{k})[i]
    if h0!=h1:
     v=t.calc((k,));c=t.calc(())
     changed.append(dict(task=t.code,year=t.period,model=m,target=a.label,slot=t.rules['files'][k][0],file=t.files[k],before=h0,after=h1,all_hits_change=v['H'][i]-c['H'][i],false_change=c['minusF'][i]-v['minusF'][i]))
save(out/'warnings.csv',summary);save(out/'critical.csv',changed);save(out/'event_hits.csv',episodes)
p=tasks.Panel('D6',tasks.issue('D6'))
t=next(tasks.radio([prior/'radio1/chronos2.csv',prior/'radio1/bolt.csv']))
t.code='T3'
t.names=[*t.names[:-2],'chronos2','bolt','prior_to_current','prior_to_forecast']
print(t.names)
assert t.names[:4]==['trend','midpoint','persistence','bulletin']
preds=[{r['id']:float(r['p']) for r in read(prior/f'radio1/{m}.csv')} for m in ('chronos2','bolt')]
query=list(tasks.radio_queries(tasks.issue('D6')))
labels=[];units=[];detail=[];hot=[];activity=[]
for z,(d,target,h,(cur,prev),states,pred) in enumerate(p.rows):
 i=p.index[cur];j=p.index.get(prev)
 x=float(states[0]['current']);b=float(states[0]['forecast'])
 assert states[0]['prior']!='' or j is None
 y=p.obs[target]
 forecast=np.array([pred[n] for n in t.names[:4]]+[[m[query[2*z+r]['id']] for r in (0,1)]+[100.] for m in preds]+[[pred['trend'][0],x,100],[pred['trend'][0],b,100]])
 keys,ix=([i],[0,2]) if j is None else ([j,i],[0,1,2,2])
 v=-np.rint(abs(forecast[:,ix].T-y)*1e7).astype('i8')
 units.append(tasks.unit(keys,v,d))
 hot.append(abs(y-x)>=20);activity.append(solar(d[:10]))
 if j is not None:
  detail.append(dict(issue=d,target=target,lead=h,prior_file=t.files[j],id=j,current=x,bulletin=b,observed=y,intact=forecast[0,0],backup=forecast[0,1],change=abs(x-y)-abs(forecast[0,1]-y)))
hot=np.array(hot);act=np.array(activity)
for label,g in [('all',np.ones(len(hot),bool)),('ramp',hot),('rest',~hot),('high',act>=150),('low',act<150)]:
 sub=[a for a,h in zip(units,g) if h]
 for i in range(1,len(t.names)):report(t,sub,i,0,label,len(sub)*1e7)
for name in ['chronos2','bolt']:
 x=next(r for r in ranges if r['a']==name and r['metric']=='all')
 y=read(prior/f'score1/T3{name}/summary.csv')[0]
 assert abs(x['low']+float(y['high']))<1e-7 and abs(x['high']+float(y['low']))<1e-7
save(out/'radio_trace.csv',detail);save(out/'ranges.csv',ranges)
print('complete',len(ranges),len(changed))
