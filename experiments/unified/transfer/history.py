from kpcheck import *
def match(a,b):
 for k in ['target','issue','ids','slots','files','y','lead','kp']:assert np.array_equal(getattr(a,k),getattr(b,k))
def restrict(d):
 e=copy(d);sel=np.array([x[5:10]<='09-30' for x in d.target]);assert sel.sum()==3840
 for k in ['target','issue','ids','length','y','kp','p','lead','seed']:setattr(e,k,getattr(d,k)[sel])
 ids0=np.unique(e.ids[e.ids>=0]);assert np.array_equal(ids0,np.arange(len(ids0)))
 e.t=1920;e.n=len(ids0);e.cap=e.n//20
 for k in ['slots','files','cuts']:setattr(e,k,getattr(d,k)[:e.n])
 return e
def run():
 v,a,b,f,w,g=[panel(n) for n in ['fixed-valid24','fixed-year25','fixed-year26','fixed-later','rolling-year25','rolling-later']]
 match(a,w);match(f,g)
 for k in ['target','issue','p','kp','y','lead']:
  assert np.array_equal(getattr(b,k)[b.target>='2026-02-03'],getattr(f,k))
 for d,other in [(v,a),(w,g)]:
  history=view(*d.name.split('-'));assert history.stop<=min(other.issue)
  assert np.array_equal(historical_labels(history),d.kp[:d.t]) and np.array_equal(history.ids,d.ids)
 assert np.array_equal(a.y,w.y)
 early=restrict(a);annual=[];monthly=[];catalog=[];sums=[];edges=[];items=[];leave=[];calendar=[]
 def tab(d,q,tag,rule):
  y=d.y[:d.t];neg=y==0;mm=np.array([s[:7] for s in d.target[:d.t]])
  cv=(d.ids[:,0]>=0).reshape(2,-1);both=cv.all(0)
  f=(d.p[:,0].reshape(2,d.t,d.m)>q[:,None,:]).any(0)
  gr=comparison.episodes(y);starts=np.array([a[0] for a in gr]);strong=np.array([d.kp[a].max()>=21 for a in gr])
  date=np.array([s[5:10] for s in d.target[:d.t]])
  common=(date>='02-04')&(date<='09-30')&(date!='02-29')
  selections=[('full',np.ones(d.t,bool)),('matched',common)]+[(s,mm==s) for s in sorted(set(mm))]
  if d is early:selections=[('full',np.ones(d.t,bool))]
  for label,take in selections:
   base=dict(panel=tag,rule=rule,window=label)
   annual.append(dict(**base,bins=take.sum(),positive=y[take].sum(),activity_pct=100*y[take].mean(),events=take[starts].sum(),strong=(take[starts]&strong).sum(),covered24=cv[0,take].sum(),covered48=cv[1,take].sum(),both=both[take].sum(),both_pct=100*both[take].mean(),call_pct=100*cv[:,take].mean()))
   for kind,sub in [('all',take),('both',take&both),('partial',take&~both)]:
    sel=sub&neg
    for j,n in enumerate(d.models):
     monthly.append(dict(**base,subset=kind,model=n,negative=sel.sum(),fp=f[sel,j].sum(),fp_pct=100*f[sel,j].mean() if sel.any() else '',q24=q[0,j],q48=q[1,j]))
 def test(d,q,tag,rule):
  meta=dict(panel=tag,rule=rule);t,p,s,w,play=compute(d,q,meta,True)
  sums.extend(s);edges.extend(p);items.extend(w)
  if rule=='joint':
   for i,k in enumerate(t.files):calendar.append(dict(panel=tag,id=i,file=k,slot=d.slots[i],cut_before=int(i in t.cuts)))
   units=build(d,q)[1]['H']
   for m in sorted(set(s[:7] for s in d.target)):
    keep=[u for u in units if u.label[:7]!=m]
    drop=[u for u in units if u.label[:7]==m]
    def omit(mask):
     amt=sum((u.v[sum(1<<i for i,k in enumerate(u.keys) if k in mask)] for u in drop),np.zeros(6,dtype=int))
     return dict(H=play(mask)['H']-amt)
    o=verify(t,keep,omit,'H',dict(**meta,month=m,removed=len(drop)),False)
    leave.extend(o)
  print(tag,rule,len(edges),flush=True)
 for rule in ['joint','per']:
  old=calibrate(v,rule);new=comparison.cutoff(a,5,refresh=True) if rule=='per' else calibrate(a,rule);rolling=calibrate(w,rule)
  for d,q,tag in [(v,old,'val24'),(a,old,'test25'),(b,old,'test26'),(a,new,'val25_fixed'),(w,rolling,'val25_rolling')]:
   tab(d,q,tag,rule)
  for d,q,tag in [(early,old,'fixed25'),(f,old,'fixed26'),(f,new,'recal26'),(g,rolling,'refit26')]:
   tab(d,q,tag,rule);test(d,q,tag,rule)
 for n,z in [('hist_windows',annual),('hist_alarm',monthly),('hist_summary',sums),('hist_pairs',edges),('hist_services',items),('hist_delete',leave),('hist_calendar',calendar)]:write(n,z)
if __name__=='__main__':run()
