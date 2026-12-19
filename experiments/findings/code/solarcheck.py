from pathlib import Path
import sys,os
sys.path.insert(0,str(Path('../models').resolve()))
from flux import *
sys.path.insert(0,str(Path.cwd()))
from score import solar
old,early,x,truth=build()
s=load_dataset('D6').split()
assert max(s.val.target)[:10]<min(early) and max(early)<min(s.test.issue)[:10]
season=[i[:10] for i in old]
raw={a:{d[:10]:v for d,v in zip(z.issue,z.x[:,0])} for a,z in zip(('tr','va','main'),[s.train,s.val,s.test])}
raw['2023']={dt:x(dt,21)[0] for dt in early}
# Missing forecasts at other leads cannot be used for selection of input measurements.
raw['2023']={plus('2023-02-01',j):x(plus('2023-02-01',j),21)[0] for j in range(331)}
def design(period,dates,n):
 a=np.array([[raw[period].get(plus(d,-j),np.nan) for j in range(n-1,-1,-1)] for d in dates])
 assert np.isfinite(a[:,-1]).all()
 for j in range(1,n):
  a[:,j]=np.where(np.isfinite(a[:,j]),a[:,j],a[:,j-1])
 return np.where(np.isfinite(a),a,a[np.arange(len(a)),np.argmax(np.isfinite(a),axis=1)][:,None])
def split(a,h,period):
 ok=np.flatnonzero((a.x[:,4]==h)&np.isfinite(a.x[:,:2]).all(1))
 if period=='main':
  ids={a.issue[i]:i for i in ok};ok=np.array([ids[i] for i in old])
 return [a.issue[i][:10] for i in ok],a.x[ok,:3],None if a.y is None else a.y[ok],ok
losses={};detail=[]
for h in [21,45,69]:
 sets={k:split(a,h,k) for k,a in zip(['tr','va','main'],[s.train,s.val,s.test])}
 sets['2023']=(early,np.array([x(d,h) for d in early]),None,None)
 pred={p:{'persistence':u[1][:,0],'issued':u[1][:,1]} for p,u in sets.items() if p not in ['tr','va']}
 for n in (27,81):
  D={p:design(p,v[0],n) for p,v in sets.items()}
  coef=np.linalg.lstsq(D['tr'],sets['tr'][2],rcond=None)[0]
  for p in pred:pred[p]['Direct'+str(n)]=np.maximum(0,D[p]@coef)
  np.testing.assert_allclose(solar(s,n)[sets['main'][3]],pred['main']['Direct'+str(n)],atol=1.e-7)
 for long in (False,True):
  def features(k):
   dates,A,_,_=sets[k];v=A[:,[0,2]]
   if long:v=np.c_[v,[[raw[k].get(plus(d,-j),np.nan) for j in range(1,28)] for d in dates]]
   return v
  A,B=features('tr'),features('va')
  for k in pred:
   err,pen,z=min((np.mean(abs(w-sets['va'][2])),l,v) for l,w,v in models('ridge',[A,B,features(k)],sets['tr'][2]))
   tag='long' if long else 'short'
   pred[k][tag]=z
 for p,ps in pred.items():
  dates=sets[p][0];y=np.array([truth[plus(d,(h+3)//24)] for d in dates])
  for name,z in ps.items():
   err=abs(y-z);losses[p,name,h]=err
   detail.append(dict(period=p,lead=h,method=name,mae=err.mean(),n=len(err)))
   if p=='main' and name in ('short','long'):
    ref,=[v for v in rows(E/'validation/results/radio.csv') if v['model']=='ridge' and v['lead']==str(h) and v['history']==name]
    print(name,h,err.mean(),ref['without'])
out=[]
for p,dates in [('main',season),('2023',early)]:
 for m in pred[p]:
  z=np.mean([losses[p,m,h] for h in (21,45,69)],0)
  detail.append(dict(period=p,lead='all',method=m,mae=z.mean(),n=len(z)))
  for ref in ['long','short','issued','persistence']:
   if ref==m:continue
   delta=z-np.mean([losses[p,ref,h] for h in (21,45,69)],0)
   for item in stats(m+'-'+ref,dates,delta):out.append(dict(period=p,**item))
save('solar',detail);save('solar_hac',out)
