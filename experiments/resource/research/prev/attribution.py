from prep import *
from datetime import datetime
from compare import clusters
out=Path(sys.argv[1]).resolve();out.mkdir()
os.chdir(prior/'a4');os.environ['EXPERIMENTS']=str(ex)
sys.path.insert(0,str(prior/'a4'))
from panels3 import kp,tasks
alerts=[]
for t in kp():
 d=t.events.st.d
 for r in read(home/'c2/critical.csv'):
  if r['task']!='T1' or r['year']!=t.period:continue
  j=t.names.index(r['model']);lost=t.files.index(r['file'])
  group=t.events.groups[list(t.events.names).index(r['target'])]
  for a in group:
   for h,lead in enumerate([24,48]):
    i=a+h*d.t
    if lead-3*(a-group[0])<12 or d.ids[i,0]!=lost:continue
    rank=1 if d.length[i]>1 else 4
    p=d.p[i,0,j];q=d.p[i,rank,j];cut=t.aux['q'][h,j]
    if (p>cut)!=(q>cut):
     alerts.append(dict(model=r['model'],event=r['target'],peak_thirds=t.events.peak[list(t.events.names).index(r['target'])],file=r['file'],issue=d.issue[i],target=d.target[i],notice=lead-3*(a-group[0]),p=p,fallback_p=q,threshold=cut,replacement=t.files[d.ids[i,rank]] if rank<4 else 'Base'))
save(out/'alerts.csv',alerts)
print('alerts',len(alerts))
t=next(tasks.radio([prior/'radio1/chronos2.csv',prior/'radio1/bolt.csv']))
pan=tasks.Panel('D6',tasks.issue('D6'))
err=-np.stack([a.v[0] for a in t.units])/1e7
date0=np.array([d[:10] for d,*_ in pan.rows])
lead=np.array([int(h) for d,u,h,*_ in pan.rows])
flux=np.array([solar(d) for d in date0])
y=np.array([pan.obs[u] for d,u,*_ in pan.rows])
x=np.array([s[0]['current'] for d,u,h,k,s,p in pan.rows],float)
assert np.allclose(abs(y-x),err[:,2])
yr=np.array([int(d[:4]) for d in date0])
forecast=np.array([float(s[0]['forecast']) for d,u,h,k,s,p in pan.rows])
assert np.allclose(abs(y-forecast),err[:,3])
hot=abs(y-x)>=20
assert hot.sum()==558 and (flux>=150).sum()==1776
block=clusters(date0,np.zeros(len(yr)),28).reshape(-1)
W=np.zeros((2000,1+max(block)))
rng=np.random.default_rng(20261218)
for year in sorted(set(yr)):
 j=np.unique(block[yr==year]);W[:,j]=rng.multinomial(len(j),[1/len(j)]*len(j),size=len(W))
def avg(mask,D):
 n=np.bincount(block[mask],minlength=W.shape[1]);den=W@n
 z=np.bincount(block[mask],weights=D[mask],minlength=W.shape[1])
 return D[mask].mean(),(W@z)/np.where(den>0,den,np.nan)
a=[]
for span in ['pool',2024,2025,2026,21,45,69]:
 mask=(yr==span if span in (2024,2025,2026) else np.ones(len(yr),bool) if span=='pool' else lead==span)
 for j,ref in [(0,'trend'),(2,'persistence')]:
  for i,m in [(4,'chronos2'),(5,'bolt'),(3,'bulletin'),(0,'trend')]:
   if i==j:continue
   D=err[:,i]-err[:,j]
   for name,g,v in [('forecast20',abs(forecast-x)>=20,np.isfinite(x)),('flux',flux>=150,np.isfinite(flux)),('ramp',hot,np.isfinite(y)),('low_ramp',hot,flux<150),('high_ramp',hot,flux>=150)]:
    L=mask&v&~g;H=mask&v&g
    if not L.any() or not H.any():continue
    l,b=avg(L,D);h,c=avg(H,D)
    delta=c-b;delta=delta[np.isfinite(delta)]
    lo,hi=np.quantile(delta,[.025,.975]) if len(delta)>=1900 else ('','')
    a.append(dict(span=span,ref=ref,model=m,group=name,n0=L.sum(),n1=H.sum(),blocks0=len(set(block[L])),blocks1=len(set(block[H])),delta0=l,delta1=h,diff=h-l,lo=lo,hi=hi,valid=len(delta)))
save(out/'interactions.csv',a)
print('complete',len(a))
