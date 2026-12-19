from base_exp import *
from datetime import date,timedelta
sys.path.insert(0,str(B))
from factorial import get
from spacewx.core import read
from collections import Counter,defaultdict
root=E/'flare'
reports={v['date']:v['status'] for v in rd(root/'data/reports.csv')}
src=js(root/'sources.json');flux=defaultdict(float)
for v in rd(root/'data/xra.csv'):
 if not v['peak_utc']:continue
 day=v['peak_utc'][:10];c=v['class']
 if c.startswith(('M','X')):
  assert float(c[1:])>0  # Two M0.9 entries are below M1.0.
  flux[day]=max(flux[day],(10 if c[0]=='X' else 1)*float(c[1:]))
def prev(day):return (date.fromisoformat(day)-timedelta(days=1)).isoformat()
def good(d):return all(reports[v]=='ok' for v in [prev(d),d])
def known(d):return max(src[v.replace('-','')+'events.txt']['modified'] for v in [prev(d),d])
days=rd(root/'data/days.csv')
for d in days:
 key=d['target_utc'][:10]
 assert (str(int(flux[key]>=10)) if good(key) else '')==d['edited'],(key,flux[key],d)
s=get('D5')[1][0]
original={r['target_utc']:r['edited'] for r in read('D5','verify')}
def unpack(a,stop):
 sel=(a.group=='header/3')
 idx=np.flatnonzero(sel)
 times=a.target[idx]
 assert len(set(times))==len(idx)
 for j in range(4):
  i=np.flatnonzero(a.group=='header/'+str(j))
  assert np.array_equal(a.target[i],times)
  assert (a.issue[i]<a.target[i]).all()
  if j==0:stack=[]
  stack.append(a.x[i,:j+1])
 status=np.array([good(t[:10]) for t in times])
 vals=np.array([flux[t[:10]] for t in times])
 if stop:
  assert status.all() and max(known(t[:10]) for t in times)<stop
  assert np.array_equal(vals>=10,a.y[idx])
 else:
  assert all((str(int(v>=10)) if g else '')==original[d] for v,g,d in zip(vals,status,times))
 return times,status,vals,stack
a,b,c=[unpack(p,q) for p,q in [(s.train,min(s.val.issue)),(s.val,min(s.test.issue)),(s.test,None)]]
print([(len(v[0]),v[1].sum()) for v in [a,b,c]],flush=True)
table=[];fit=[];gain=[];sensitivity=[];counts=[]
for label,thr in [('M1+',1),('M5+',5),('X1+',10)]:
 y,Y,u=[(r[2]>=thr).astype(float) for r in [a,b,c]]
 P=[]
 for j in range(4):
  x,v,t=[z[3][j] for z in [a,b,c]]
  pr,alpha,val=reg(x,y,np.ones(len(y))/len(y),v,Y,np.ones(len(Y))/len(Y),t,True)
  P.append(pr)
  fit.append(dict(level=label,cycle=j,alpha=alpha,validation=val,train=len(y),train_positive=int(y.sum()),validation_n=len(Y),validation_positive=int(Y.sum())))
 P=np.array(P).T;assert P.shape==(605,4)
 for yr in ['2025','2026']:
  ix=np.flatnonzero((c[0].astype('U4')==yr)&c[1]);U=u[ix];dates=c[0][ix]
  assert len(ix) in [328,270]
  err=(P[ix]-U[:,None])**2
  prior=((y.mean()-U)**2).mean()
  pt,samp,blocks=boot(dates,err)
  for j in range(4):
   lo,hi=ci(samp[:,0]-samp[:,j])
   table.append(dict(level=label,year=yr,cycle=j,n=len(ix),positive=int(U.sum()),blocks=blocks,current_available=int(np.isfinite(c[3][j][ix,j]).sum()),train_mean_brier=prior,brier=pt[j],gain_over_first=pt[0]-pt[j],lo=lo,hi=hi,positive_loss=err[U==1,j].mean(),negative_loss=err[U==0,j].mean(),alerts_mean=P[ix,j].mean()))
   for part,mask in [('early',np.arange(len(ix))<len(ix)//2),('late',np.arange(len(ix))>=len(ix)//2)]:
    sensitivity.append(dict(level=label,year=yr,half=part,cycle=j,n=mask.sum(),positive=int(U[mask].sum()),gain=(err[mask,0]-err[mask,j]).mean()))
  for stratum,z in [('positive',U==1),('negative',U==0),('all',U>=0)]:
   for j in [1,2,3]:
    gain.append(dict(level=label,year=yr,stratum=stratum,cycle=j,n=z.sum(),mean_gain_vs_first=(err[z,0]-err[z,j]).mean(),contribution=(err[z,0]-err[z,j]).sum()/len(ix)))
 np.savez(local/(label[:2]+'.npz'),p=P)
save('flare',table);save('flare_fits',fit);save('flare_class',gain);save('flare_halves',sensitivity)
