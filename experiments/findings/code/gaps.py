from pathlib import Path
import os,sys,csv,itertools,collections
from datetime import datetime,timedelta
import numpy as np
root=Path.cwd();H=root.parent/'archive';E=Path(os.environ['EXPERIMENTS'])
sys.path.insert(0,str(H));os.chdir(H)
from core import p,rd,wr,tasks
from spacewx.core import read
def write(k,v):wr(root/(k+'.csv'),v)
slots=rd(H/'slots.csv');files=rd(E/'unified/matrix/out/files.csv')
maskdata=rd(H/'masks.csv')
kp={r['target_utc']:int(r['kp_thirds']) for f in ['data','data-2026'] for r in rd(E/f'kp/{f}/observations.csv')}
actual=[];diag=[];raw=[];M={}
for year in ('2025','2026'):
 for task,tag in [('R1','KP'),('R2','D5')]:
  v=[x for x in files if x['period']==year and x['task']==tag]
  orig=[x for x in slots if x['year']==year and x['task']==task and x['source']=='NOAA']
  assert [(q['slot'],q['file']) for q in orig]==[(q['slot'],q['file']) for q in v]
  other={x['slot'] for x in slots if x['year']==year and x['task']==task and x['source']=='IEM'}
  miss=[j for j,q in enumerate(v) if q['slot'] not in other]
  if task=='R1':
   masks={int(q['offset']):list(map(int,q['lost'].split())) for q in maskdata if q['year']==year and q['offset']!='-1'}
   assert masks[0]==miss,(miss,masks[0])
   for kind,start,end in [('previous24',-24,0),('following48',3,51)]:
    marks=[]
    for j,row in enumerate(v):
     base=datetime.fromisoformat(row['slot'][:13]+':00:00')
     vals=[kp.get((base+timedelta(hours=a)).isoformat()+'Z') for a in range(start,end,3)]
     marks.append(-1 if None in vals else int(max(vals)>=15))
     raw.append(dict(year=year,index=j,slot=row['slot'],lost=int(j in miss),period=kind,active=marks[-1]))
    mark=np.array(marks)
    num=lambda u:int(sum(mark[u]==1))
    cnt=lambda u:int(sum(mark[u]>=0))
    ids=list(range(len(mark)));use=[m for m in masks.values() if cnt(m)==len(m)]
    seen=num(miss);z=[num(m) for m in use]
    diag.append(dict(year=year,period=kind,total=len(mark),verified=cnt(ids),active=num(ids),missing=len(miss),verified_missing=cnt(miss),active_missing=seen,shifts=len(z),min=min(z),median=np.median(z),max=max(z),at_least_observed=sum(q>=seen for q in z)))
  M[year,task]=set(v[j]['slot'] for j in miss)
  actual.append(dict(task=task,year=year,ncei=len(v),iem=len(other),unmatched=len(miss),shared_gaps=len(M[year,task]&M[year,'R1']),gap_ids=' '.join(map(str,miss))))
write('archive',actual);write('activity',diag);write('activity_windows',raw)
print(actual,diag,flush=True)
flares=[]
for t in [t for t in p.setup()[0] if t.task=='D5' and t.rule=='original']:
 y=t.period;gap=next(q for q in actual if q['year']==y and q['task']=='R2')
 assert list(t.files)==[q['file'] for q in files if q['period']==y and q['task']=='D5']
 play=p.replay(t)
 for sc,m in [('intact',()),('archive',tuple(map(int,gap['gap_ids'].split())))]:
  z=play(m)
  for j,n in enumerate(t.names):
   flares.append(dict(year=y,name=n,scenario=sc,hits=z['H'][j],false_days=z['F'][j]))
write('flare',flares)
test=read('D6','test');truth={q['target_utc']:float(q['flux']) for q in read('D6','verify') if q['flux']}
cnt=collections.Counter(q['report'] for q in test if q['report'])
margins=[]
for group in ('main','edge','reserve'):
 for h in ('21','45','69','all'):
  rr=[q for q in test if (h=='all' or q['lead_h']==h) and ('reserve' if not q['report'] else 'edge' if cnt[q['report']]<3 else 'main')==group]
  def mae(key):
   return np.mean([abs(float(q[key] or q['reserve'])-truth[q['target_utc']]) for q in rr]) if rr else ''
  margins.append(dict(group=group,lead=h,n=len(rr),issues=len(set(q['issue_utc'] for q in rr)),prior_only_missing=sum(not q['prior'] and bool(q['report']) for q in rr),persistence_mae=mae('current'),issued_mae=mae('forecast')))
write('flux',margins)
print('flux',[q for q in margins if q['lead']=='all'])
