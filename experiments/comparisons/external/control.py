"""Exploratory checks after inspecting the planned pooled estimates."""
from solar import *
from factorial import rfit,get,B,F,local
from dataclasses import replace

import lightgbm as lgb
assert lgb.__version__=='4.6.0'
def run():
 t,ix,v=grid('test')
 labels={q['issue_utc']:float(q['truth_nt']) for q in rd(F/'local/D2/dst-grid/inputs/grid.csv')}
 sets=[];rows=[];sim=[]
 for s in get('D2')[1][:2]:
  yr=s.fold
  u=s.test.issue.astype('U13').astype('datetime64[h]')
  y=np.array([labels[z] for z in s.test.issue])
  i=(u-t[0]).astype(int)[:,None]-np.arange(25,1,-1)
  eligible=i[:,-1]<=ix[-1];ext=v[np.minimum(i,ix[-1])];full=eligible&np.isfinite(ext).all((1,2))
  old=s.test.x.reshape(len(u),24,5);new=old.copy()
  assert np.isfinite(old[full]).all()
  new[full,:,1:4]=ext[full]
  from fit import trees
  a,b,c=s.train,s.val,s.test
  state=trees(a.x,a.y,a.weight,b.x,b.y,b.weight,c.x,'D2')[-1]
  tree=lgb.Booster(model_str=state['model'])
  _,_,_,_,fn=rfit('D2',s,'full')
  def predict(x):
   q=replace(s.test,x=x.reshape(len(u),-1))
   return np.c_[fn(q),tree.predict(q.x,num_threads=2)]
  orig=predict(old)
  np.testing.assert_allclose(orig,np.load(local/('D2_'+yr+'_score.npz'))['test'][:,2:],atol=1e-8,rtol=0)
  changed=predict(new)
  sets.append((y[eligible],orig[eligible],changed[eligible],full[eligible],u[eligible]))
 for yr,arr in [('2023',sets[0]),('2024',sets[1]),('both',[np.concatenate(col) for col in zip(*sets)])]:
  y,p,q,m,t=arr
  for j,name in enumerate(['ridge','tree']):
   a=rms(p[:,j]-y);b=rms(p[m,j]-y[m]);c=rms(q[m,j]-y[m])
   rows.append(dict(year=yr,model=name,n=len(y),kept=m.sum(),full=a,subset=b,substituted=c,selection=b-a,values=c-b,total=c-a,changed=(np.abs(q[m,j]-p[m,j])>1e-6).sum()))
  # Same numbers retained per calendar month x UTC issue hour. A descriptive reference, not a dependence-aware test.
  rng=np.random.default_rng(20261219);idx=t.astype('datetime64[M]').astype(int)*24+t.astype(int)%24
  weight=np.zeros((2000,len(y)),bool)
  for key in np.unique(idx):
   ind=np.flatnonzero(idx==key);n=m[ind].sum()
   weight[:,ind]=np.argsort(np.argsort(rng.random((len(weight),len(ind))),axis=1),axis=1)<n
  assert (weight.sum(1)==m.sum()).all()
  r=np.sqrt(weight@((p-y[:,None])**2)/m.sum());z=rms(p[m]-y[m,None])
  for label,real,ref in [('severe',(y[m]<=-100).sum(),weight.astype(float)@(y<=-100)),('model_gap',z[0]-z[1],r[:,0]-r[:,1])]:
   lo,hi=interval(ref)
   sim.append(dict(year=yr,metric=label,external=real,matched_mean=ref.mean(),matched_low=lo,matched_high=hi))
 save('substitute',rows);save('thinning',sim)
if __name__=='__main__':run()
