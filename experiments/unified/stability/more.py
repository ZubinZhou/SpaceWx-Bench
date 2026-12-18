from grid import *
def main():
 res=[];fout=[]
 for t in kp():
  play=replay(t);d,b=raw(t,scoring(t,True)[1],11)
  for r in [2,4,0]:
   for i,j in pairs(range(11),2):
    def one(i,j):
     v,mask=solve(t,d[:,:,j]-d[:,:,i],t.cap,r);z=play(mask)['F']
     assert v-b[i]+b[j]==z[i]-z[j]
     return v-b[i]+b[j],ids(mask)
    v,l=one(i,j);w,h=one(j,i)
    fout.append(dict(year=t.period,runs=r or 'free',a=t.names[i],b=t.names[j],F_low=v,F_high=-w,min_ids=l,max_ids=h))
  ix,missing=ar.calendar(t,t.period[-2:])
  mask=sorted(ix[x] for x in missing)
  starts=[j for j in mask if j-1 not in mask or j in t.cuts]
  seen=set()
  for cap in range(1,1+max(kp_stress.shape(mask,t))):
   cut=tuple(j for j in mask if j-max(s for s in starts if s<=j)<cap)
   if cut in seen:continue
   seen.add(cut)
   assert len(kp_stress.shape(cut,t))==len(starts)
   valid=kp_stress.rolls(t,ix,tuple(mask))
   # Match shifts exactly. Translate by the same number of days, preserving onset and clock.
   dt={j:k for k,j in ix.items()};day=kp_stress.timedelta(days=1)
   start=min(ix).replace(hour=0,minute=0);period=day*((max(ix)-start).days+1)
   masks=[tuple(sorted(ix[start+(dt[j]-start+day*off)%period] for j in cut)) for off in valid.values()]
   retain=[i for i,l in enumerate(masks) if kp_stress.shape(l,t)==kp_stress.shape(cut,t)]
   # A rotation may cut a long run around the end of the study. All shorter runs must match.
   assert len(retain)==len(valid)
   if cap==1:previous=None
   if previous:assert all(set(a)<=set(b) for a,b in zip(previous,masks))
   previous=masks
   for k in ['H','U']:
    z=np.array([play(l)[k] for l in masks]);a=(z[:,:,None]-z[:,None,:]).min(0)
    res.append(dict(year=t.period,max_length=cap,files=len(cut),runs=len(starts),rotations=len(masks),metric=k,strict=sum(a[i,j]>0 or a[j,i]>0 for i,j in pairs(range(11),2)),flip=sum(a[i,j]<0 and a[j,i]<0 for i,j in pairs(range(11),2)),original_ids=ids(cut)))
 save(out/'durations.csv',res);save(out/'false_hours.csv',fout)
if __name__=='__main__':main()
