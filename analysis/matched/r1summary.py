from studyio import *
from itertools import product
names=['Always_cal','Bulletin','Combined']
ledger=read(here/'work/event_ledger.csv')
scores=read(repo/'analysis/policy/results/r1_scores.csv')
cal=read(out/'r1_calibration.csv');pairs=read(out/'r1_pairs.csv')
hits=[];lead=[];summary=[]
for scope in ['all','2025','2026']:
 ls=[r for r in ledger if scope=='all' or r['year']==scope]
 n=len(ls)
 a=np.array([[int(r[k]) for k in names] for r in ls])
 strong=np.array([int(z['peak_kp_thirds'])>=21 for z in ls])
 assert (a.max(axis=1)<=48).all() and np.all((a==0)|(a>=12))
 for pat in product([0,1],repeat=3):
  mark=((a>0)==pat).all(1)
  hits.append(dict(scope=scope,**dict(zip(names,pat)),n=int(mark.sum()),strong=int(np.sum(mark&strong))))
 for j,k in enumerate(names):
  if j!=2:
   for m in ['all','shared','added','lost']:
    z=a[:,2]>0;x=a[:,j]>0
    use={'all':x|z,'shared':x&z,'added':~x&z,'lost':x&~z}[m]
    v,ct=np.unique(a[use,2]-a[use,j],return_counts=True)
    for w,c in zip(v,ct):lead.append(dict(scope=scope,baseline=k,kind=m,lead_hours_change=w,n=c))
  src=[r for r in scores if r['scenario']=='available' and (scope=='all' or r['year']==scope) and r['model']==k]
  ref,=[r for r in cal if r['year']==('both' if scope=='all' else scope) and r['lead']=='both' and r['model']==k]
  ns=sum(int(r['calls']) for r in src);H=sum(int(r['hits']) for r in src);F=sum(int(r['false_hours']) for r in src)
  assert H==np.sum(a[:,j]>0) and n==sum(int(r['events']) for r in src)
  equal(sum(int(r['calls'])*float(r['brier']) for r in src)/ns,float(ref['brier']))
  equal(48*H-F,sum(int(r['u48']) for r in src))
  summary.append(dict(scope=scope,service=k,events=n,hits=H,high_peak_hits=int(np.sum(strong&(a[:,j]>0))),false_hours=F,U48=48*H-F,calls=ns,brier=ref['brier']))
save('r1_threeway',hits);save('r1_timing',lead);save('r1_summary',summary)
print(*summary[:3],sep='\n')

