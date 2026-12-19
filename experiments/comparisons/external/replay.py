from pathlib import Path
import sys,collections
HERE=Path(__file__).resolve().parent
U=Path.cwd()/'external-results'
U.mkdir(exist_ok=True)
sys.path[:0]=[str(U/'vendor'),str(HERE.parent/'code')]
from join_ops import records,rd,np,B,Z
from weatherbenchX.data_loaders import base,latency_wrappers as lw
from solar import save
import service as sv
class SelectorOnly(base.DataLoader):
 def _load_chunk_from_source(self,*a,**k):raise NotImplementedError
loader=SelectorOnly()
def select(rows,i,header):
 # SpaceWx adapter supplies the target-specific rows and, if requested, the printed-time gate.
 candidates={np.datetime64(a[0][:-1],'s'):a for a in rows if not header or a[1]<=i}
 assert len(candidates)==sum(not header or a[1]<=i for a in rows)
 while candidates:
  wrapper=lw.ConstantLatencyWrapper(loader,np.timedelta64(0,'s'),np.array(list(candidates)))
  key=wrapper.get_available_init_time(np.datetime64(i[:-1],'s'))
  if key is None:break
  yield candidates.pop(key)
def main():
 db=records();f=sv.t.flare;data=f.source()['panels']
 slots={(r[4],r[0]) for group in db.values() for r in group}
 qt=f.thresholds(data['val'],len(f.NAMES),5)
 agg=[];details=[];out=[]
 for obj in sv.t.kp(joint=True):
  ev=obj.events;d=ev.st.d;yr=obj.period
  fileix={x:j for j,x in enumerate(d.files)}
  ids=np.full_like(d.ids,-1);late=changed=diff=0
  for n,(i,t) in enumerate(zip(d.issue,d.target)):
   rows=db.get(t,[])
   nominal=next(select(rows,i,False),None)
   allrows=list(select(rows,i,True))
   act=allrows[0] if allrows else None
   late+=int(nominal is not None and nominal[1]>i)
   diff+=int(nominal!=act)
   changed+=int(nominal!=act and (not act or nominal[3]!=act[3]))
   ids[n,:len(allrows)]=[fileix[r[4]] for r in allrows]
  np.testing.assert_array_equal(ids,d.ids)
  # Reconstruct alert identities. A hit must be at least 12 h before onset, either lead.
  def warn(rank):
   flags=ev.alert[np.arange(2*d.t),rank].reshape(2,d.t,d.m)
   lead=np.array([24,48])[:,None,None]-ev.delta[None,:,None]
   hits=np.maximum.reduceat(np.where(flags[:,ev.idx],lead,-999),ev.reduce,axis=1)>=12
   return np.concatenate([hits.any(0),flags[:,d.y[:d.t]==0].any(0)])
  first=np.where(ids[:,0]>=0,0,4)
  baseline=warn(first)
  known=ev.replay(())
  for j,m in enumerate(d.models):
   assert (baseline[:len(ev.groups),j].sum(),3*baseline[len(ev.groups):,j].sum())==(known[m]['all'],known[m]['false'])
  flare=collections.defaultdict(list)
  for day in data[yr].values():
   if day['y'] is None:continue
   for slot,name in f.day_links(day):
    if name in fileix:assert (name,slot) in slots
    flare[name].append(day)
  common=sorted(set(flare)&set(fileix))
  counts=np.zeros((d.m,len(f.NAMES),3),int);sub=0
  for name,j in fileix.items():
   hit=ids[:,0]==j;back=hit&(ids[:,1]>=0)
   sub+=back.sum()
   assert not np.any((ids[:,1:]==j)&hit[:,None])
   w=warn(np.where(back,1,np.where(hit,4,first)))
   short=warn(np.where(hit,4,first))
   if name not in common:continue
   dc=(w!=baseline).any(0);dk=(w!=short).any(0)
   df=np.zeros(len(f.NAMES),bool)
   for day in flare[name]:
    before=(f.options(day,set(),len(f.NAMES))>qt).any(0)
    after=(f.options(day,{name},len(f.NAMES))>qt).any(0)
    df|=(before!=after)
   counts[:,:,0]+=dc[:,None]&df[None,:]
   counts[:,:,1]+=dk[:,None]&df[None,:]
   counts[:,:,2]+=df[None,:]
   details.append(dict(year=yr,file=name,primary=hit.sum(),restored=back.sum(),flare_days=len(flare[name]),r1_change=dc.any(),r1_backup_effect=dk.any(),r2_change=df.any(),both=dc.any() and df.any(),both_backup=dk.any() and df.any()))
  for j,m in enumerate(d.models):
   for k,model in enumerate(f.NAMES):
    out.append(dict(year=yr,r1=m,r2=model,shared=len(common),both=counts[j,k,0],both_backup=counts[j,k,1],r2_change=counts[j,k,2]))
  rows=[r for r in details if r['year']==yr]
  agg.append(dict(year=yr,calls=len(ids),late=late,nominal_different=diff,value_or_coverage=changed,matched=len(ids),edges=(ids>=0).sum(),files=len(fileix),first=(first==0).sum(),restored=sub,shared=len(rows),**{k:sum(a[k] for a in rows) for k in ['r1_change','r1_backup_effect','r2_change','both','both_backup']}))
  assert sub==(ids[:,1]>=0).sum()
 save('latency',agg);save('shared',details);save('pairs',out)
if __name__=='__main__':main()
