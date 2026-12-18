"""Replay shared endpoint lists on the fixed option archive, without the optimizer."""
from pathlib import Path
import os,sys,subprocess,tempfile,functools,csv
src=Path(__file__).resolve().parent
def main(ex):
 assert __debug__
 sys.path.insert(0,str(ex/'reliability'))
 from evaluate import panels,np,comparison,read
 import tasks
 v,*tests=panels()
 q=tasks.joint_cut(v,5)
 count=0
 for y,d in zip(['2025','2026'],tests):
  assert np.array_equal(np.flatnonzero(d.cuts),np.flatnonzero(np.diff(np.array([str(t)[:19] for t in d.slots],dtype='datetime64[s]'))!=np.timedelta64(12,'h'))+1)
  @functools.lru_cache(4000)
  def alerts(mask):
   chosen=np.where((d.ids>=0)&~np.isin(d.ids,mask),np.arange(4),4).min(1)
   a=(d.p[np.arange(2*d.t),chosen].reshape(2,d.t,d.m)>q[:,None,:])
   f=3*(a.any(0)&(d.y[:d.t,None]==0)).sum(0)
   return a,f
  @functools.lru_cache(8000)
  def score(mask,group,credit):
   a,f=alerts(mask)
   hits=[]
   for g in comparison.episodes(d.y[:d.t],7 if group=='24' else 0):
    s=g[:1] if credit=='first' else g
    ok=np.array([[24],[48]])-3*(s-g[0])>=12
    hits.append(a[:,s][ok].any(0))
   return np.array(hits,dtype=int),f
  def check(l,r):
   m=tuple(map(int,l.split()))
   assert len(m)<=d.n//20 and list(m)==sorted(set(m)) and all(0<=i<d.n for i in m)
   assert r=='free' or sum(j-1 not in m or bool(d.cuts[j]) for j in m)<=int(r)
   return m
  for x in read(src/'out/grid.csv'):
   if x['year']!=y:continue
   i,j=[d.models.index(x[k]) for k in ('a','b')]
   for tag,key in [('min','low'),('max','high')]:
    m=check(x[tag+'_ids'],x['runs']);h,f=score(m,x['group'],x['credit'])
    assert len(h)==int(x['events'])
    a,b=int(h[:,i].sum()-h[:,j].sum()),int(f[i]-f[j])
    assert (a,b)==(int(x['H'+tag]),int(x['F'+tag]))
    c=int(x['cost']);assert (c*a-b if c else a)==int(x[key])
    count+=1
  groups=comparison.episodes(d.y[:d.t],0)
  clusters=np.split(np.arange(len(groups)),np.flatnonzero(np.array([b[0]-a[-1] for a,b in zip(groups,groups[1:])])>8)+1)
  lookup={str(d.target[groups[c[0]][0]]):c for c in clusters}
  for x in read(src/'out/omit.csv'):
   if x['year']!=y:continue
   i,j=[d.models.index(x[k]) for k in ('a','b')]
   h,_=score(check(x['mask'],'2'),'3','any')
   z=np.delete(h,lookup[x['cluster']],axis=0).sum(0)
   base=score((),'3','any')[0].sum(0)
   assert np.sign(base[i]-base[j])*(z[i]-z[j])==int(x['remaining'])
   count+=1
  print(y,count,'verified',flush=True)
 assert count==11411
if __name__=='__main__':
 ex=Path(sys.argv[1]).resolve()/'experiments'
 with tempfile.TemporaryDirectory() as temp:
  cwd=os.getcwd()
  try:
   os.chdir(temp)
   subprocess.run([sys.executable,ex/'certify/options/export.py','options'],check=True)
   main(ex)
  finally:os.chdir(cwd)
