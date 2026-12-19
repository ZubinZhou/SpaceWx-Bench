from base_exp import *
sys.path.insert(0,str(B))
import service as sv
t=sv.t
runs=[];singles=[]
for obj in t.kp(joint=True):
 ev=obj.events;d=ev.st.d;yr=obj.period
 gap=tuple(sv.gap('KP',yr,d.files))
 row=np.arange(2*d.t)
 valid=d.ids>=0
 def measure(rank,score=False):
  flags=ev.alert[row,rank].reshape(2,d.t,d.m)
  lead=np.array([24,48])[:,None,None]-ev.delta[None,:,None]
  hits=np.maximum.reduceat(np.where(flags[:,ev.idx],lead,-999),ev.reduce,axis=1)>=12
  f=flags[:,d.y[:d.t]==0]
  H=hits.any(0).sum(0);F=3*f.any(0).sum(0)
  if not score:return H,F
  err=(d.p[row,rank]-d.y[:,None])**2
  return H,F,hits.sum((0,1)),3*f.sum((0,1)),err.mean(0)
 def compare(mask):
  avail=valid & ~np.isin(d.ids,mask)
  rank=np.where(avail.any(1),avail.argmax(1),4)
  return rank,np.where(avail[:,0],0,4)
 for name,mask in [('intact',()),('unmatched',gap)]:
  ref=ev.replay(mask)
  for policy,v in zip(['ordered','first_only'],compare(mask)):
   H,F,h,f,loss=measure(v,True)
   for j,m in enumerate(d.models):
    if policy=='ordered':
     assert (H[j],F[j])==(ref[m]['all'],ref[m]['false'])
    runs.append(dict(year=yr,scenario=name,policy=policy,files=len(mask),calls=len(row),events=len(ev.groups),model=m,backup=((v>0)&(v<4)).sum(),fallback=(v==4).sum(),Brier=loss[j],hits=H[j],hours=F[j],lead_hits_sum=h[j],lead_hours_sum=f[j]))
 # paired single-file removals. Keep thresholds and all unserved rows.
 dif=[]
 for i in range(len(d.files)):
  a,b=compare([i]);ha,fa=measure(a);hb,fb=measure(b)
  dif.append([ha-hb,fa-fb])
 diff=np.array(dif)
 for j,m in enumerate(d.models):
  h,f=diff[:,:,j].T
  singles.append(dict(year=yr,model=m,files=len(dif),hit_more=(h>0).sum(),hit_less=(h<0).sum(),hours_more=(f>0).sum(),hours_less=(f<0).sum(),any_change=((h!=0)|(f!=0)).sum(),min_hits=h.min(),max_hits=h.max(),min_hours=f.min(),max_hours=f.max()))
save('backup',runs);save('single',singles)
