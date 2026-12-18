from pathlib import Path
import os,sys,json,csv
import numpy as np
from sklearn.metrics import average_precision_score
root=Path.cwd();ex=root/'repo/experiments'
def save(name,L):
 with open(root/(name+'.csv'),'w') as f:
  w=csv.DictWriter(f,L[0]);w.writeheader();w.writerows(L)
sys.path.insert(0,str(ex/'decade'))
import study as st
vals,header,wire=st.forecasts();ys=st.outcomes()
hist=[]
for yr in range(2013,2027):
 I=np.array([d.year==yr for d in st.DAYS])
 for k in ['Kp','R3']:
  for clock,delay in [('header',header),('both',np.maximum(header,wire))]:
   C=((vals[k]>=0).all(2)&(delay<=5))[I]
   for typ in (['flux','edited','scale'] if k=='R3' else ['Kp']):
    v=ys[typ][I];known=(v>=0).all(1);pos=(v>=(15 if k=='Kp' else 1)).any(1)
    full=C.all(1);any1=C.any(1)
    hist.append(dict(year=yr,task=k,clock=clock,label=typ,days=len(C),slots=C.sum(),any_day=any1.sum(),full=full.sum(),known=known.sum(),positive=(known&pos).sum(),covered=(known&pos&full).sum(),usable=(known&full).sum()))
save('coverage',hist)
os.environ['EXPERIMENTS']=str(ex);os.chdir(root/'time');sys.path.insert(0,'.')
from panels3 import flare,kp
def read(p):return list(csv.DictReader(open(p)))
data=flare.source()
pred=[{r['id']:float(r['p']) for r in read(ex/('unified/stability/aligned/'+k+'.csv'))} for k in flare.NAMES[1:]]
for r,v in flare.queries(data):v[1:]=[z.pop(r['id']) for z in pred]
assert not any(pred)
q=flare.thresholds(data['panels']['val'],4,5)
Y=json.loads((root/'prev/D5.json').read_bytes())
D={k:{t:int(y) for name,arr in Y.items() if name.endswith('/header/0/'+k) for _,t,_,y in arr if y!=''} for k in ['edited','science']}
M=[];B=[];A=[];changes=[]
def stats(task,label,period,name,y,p):
 assert y.shape==p.shape
 obs=y.mean()
 M.append(dict(task=task,label=label,period=period,model=name,n=y.size,pos=y.sum(),rate=obs,mean=p.mean(),bias=p.mean()-obs,brier=((y-p)**2).mean(),positive=((p[y==1]-1)**2).mean(),negative=(p[y==0]**2).mean(),AP=average_precision_score(y,p)))
 for l,h in zip([0,.01,.05,.1,.2,.5],[.01,.05,.1,.2,.5,1.01]):
  j=(p>=l)&(p<h)
  if j.any():B.append(dict(task=task,label=label,period=period,model=name,lower=l,n=sum(j),positive=sum(y[j]),mean=p[j].mean(),rate=y[j].mean()))
days={k:v for yr in ['2025','2026'] for k,v in data['panels'][yr].items()}
for k,d in days.items():
 assert d['y']==D['edited'].get(k),(k,d['y'],D['edited'].get(k))
 if D['edited'].get(k)!=D['science'].get(k):changes.append(dict(date=k,edited=D['edited'].get(k),science=D['science'].get(k)))
print('changes',len(changes))
if changes:save('changes',changes)
for label in ('edited','science','common_edited','common_science'):
 for yr in ['2025','2026','all']:
  T=[t for t in days if (yr=='all' or t.startswith(yr)) and t in D[label.split('_')[-1]] and ('common' not in label or all(t in z for z in D.values()))]
  y=np.array([D[label.split('_')[-1]][t] for t in T])
  P=np.stack([flare.options(days[t],set(),4) for t in T])
  for i,m in enumerate(flare.NAMES):
   stats('R2',label,yr,m,y.repeat(3),P[:,:,i].flatten())
   flag=(P[:,:,i]>q[i]).any(1)
   A.append(dict(task='R2',label=label,period=yr,model=m,events=sum(y),hits=sum(flag*y),false=sum(flag*(1-y))))
for t in kp():
 d=t.events.st.d
 for i,m in enumerate(t.names[:11]):
  for h in (24,48):
   j=d.lead==h
   stats('R1','GFZ',t.period+'-'+str(h),m,d.y[j].astype(int),d.p[j,0,i])
  hit=t.metrics['H'][0];neg=t.metrics['minusF'][0]
  for threshold in (15,21):
   A.append(dict(task='R1',label='Kp'+str(threshold//3),period=t.period,model=m,events=sum(t.events.peak>=threshold),hits=sum(a.v[0,i] for a,p in zip(hit,t.events.peak) if p>=threshold),false=-sum(a.v[0,i] for a in neg)))
save('alerts',A);save('metrics',M);save('bins',B)
