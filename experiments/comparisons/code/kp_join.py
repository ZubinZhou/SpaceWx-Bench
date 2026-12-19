from join_ops import *
sys.path.insert(0,str(B))
from factorial import get
from spacewx.core import read
db=records()
s=get('KP')[1][0];stock=read('KP','test')
assert compact(stock)==recreate([(r['issue_utc'],r['target_utc']) for r in stock],db)
miss=[];diagnose=[];raw={(v['issue_utc'],v['target_utc']):v for v in read('KP','train')}
def build(d,part):
 rows=[];modes=['scheduled','header','modified']
 for (i,(t,u)) in enumerate(zip(d.issue,d.target)):
  opt=eligible(db,t,u)
  lead=int(d.x[i,2]);actual=d.x[i,1]
  if not np.isclose(actual,opt[-1][3] if opt else np.nan,equal_nan=True):
   assert part=='train' and np.isnan(actual) and opt[-1][0][:10] in ['2023-05-27','2023-02-21']
   miss.append(dict(issue=t,target=u,projected=opt[-1][0],existing=raw[t,u]['slot_utc'],action='retain_missing'))
   opt=[]
  if part=='train':opt=[v for v in opt if v[0] in kept]
  if np.isfinite(actual):assert opt and actual==opt[-1][3]
  rows.append([lead,d.x[i,0],opt[0][3] if opt else np.nan,actual])
  if part=='test':
   for mode in modes:
    v=eligible(db,t,u,mode)
    diagnose.append(dict(year=t[:4],lead=lead,clock=mode,available=int(bool(v)),versions=len(v),different=int(v!=opt),after_issue=int(bool(v) and v[-1][1]>t),data_changed=int((bool(v)!=bool(opt)) or (v and opt and v[-1][3]!=opt[-1][3]) or False)))
 return np.array(rows)
kept={raw[i,t]['slot_utc'] for i,t,x in zip(s.train.issue,s.train.target,s.train.x) if np.isfinite(x[1])}
X,V,T=[build(d,p) for d,p in zip([s.train,s.val,s.test],['train','val','test'])]
save('training_exceptions',miss)
checks=[]
for yr in ['2025','2026']:
 for lead in [24,48]:
  for clock in ['scheduled','header','modified']:
   u=[v for v in diagnose if (v['year'],v['lead'],v['clock'])==(yr,lead,clock)]
   checks.append(dict(year=yr,lead=lead,clock=clock,n=len(u),**{key:sum(v[key] for v in u) for key in ['available','versions','different','after_issue','data_changed']}))
save('clock',checks)
obs={v['target_utc']:float(v['kp_thirds']) for part in ['data','data-2026'] for v in rd(E/'kp'/part/'observations.csv')}
truth={r['target_utc']:int(r['gfz']) for r in read('KP','verify')}
other={r['target_utc']:int(r['gfz']) for r in read('D4','verify')}
assert all(truth[t]==other[t] for t in truth.keys()&other.keys())
y=np.array([truth[t] for t in s.test.target]);sev=np.array([obs[t] for t in s.test.target])
assert np.array_equal(y,sev>=15)
tags={'lead_only':[0],'first':[2,0],'latest':[3,0],'native':[1,0],'both':[1,3,0]}
P=[];fits=[]
for name,ix in tags.items():
 p,alpha,val=reg(X[:,ix],s.train.y,s.train.weight,V[:,ix],s.val.y,s.val.weight,T[:,ix],True)
 P.append(p);fits.append(dict(model=name,alpha=alpha,val=val))
P=np.array(P).T
save('kp_fits',fits)
res=[];delta=[];ext=[];nmatch=0
for year in ['2025','2026']:
 for lead in [24,48]:
  ix=np.flatnonzero((s.test.issue.astype('U4')==year)&(T[:,0]==lead)&np.isin(s.test.target,list(other)))
  nmatch+=len(ix)
  e=(P[ix]-y[ix,None])**2
  pt,sd,nb=boot(s.test.target[ix],e)
  res.append(dict(year=year,lead=lead,n=len(ix),days=len(set(s.test.target[ix].astype('U10'))),positive=int(y[ix].sum()),missing=int(np.isnan(T[ix,3]).sum()),updates=int(np.nansum(abs(T[ix,2]-T[ix,3])>0)),**dict(zip(tags,pt))))
  for i,j in [(0,1),(1,2),(0,2),(0,3),(2,4),(3,4)]:
   lo,hi=ci(sd[:,i]-sd[:,j])
   delta.append(dict(year=year,lead=lead,before=list(tags)[i],after=list(tags)[j],gain=pt[i]-pt[j],lo=lo,hi=hi,blocks=nb))
  for name,g in [('strong',sev[ix]>=21),('moderate',(sev[ix]>=15)&(sev[ix]<21)),('negative',sev[ix]<15)]:
   if g.any():ext.append(dict(year=year,lead=lead,condition=name,n=g.sum(),days=len(set(s.test.target[ix][g].astype('U10'))),**dict(zip(tags,e[g].mean(0))),gain=(e[g,3]-e[g,4]).mean(),contribution=(e[g,3]-e[g,4]).sum()/len(ix)))
print('matched',nmatch,len(set(s.test.target)&set(other)),len(miss))
save('kp',res);save('kp_gains',delta);save('extreme_kp',ext)
