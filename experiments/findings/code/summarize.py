import os,csv,collections,itertools,json
from pathlib import Path
import numpy as np
E=Path(os.environ['EXPERIMENTS']); H=Path.cwd().parent/'archive'
def rd(f):
 with open(f,encoding='utf-8-sig') as g:return list(csv.DictReader(g))
def wr(f,rows):
 with open(f+'.csv','w',newline='') as g:
  w=csv.DictWriter(g,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def s(v):return int(v>0)-int(v<0)
def order(lo,hi):return int(int(lo)>0)-int(int(hi)<0)
def trans(ab,cd):
 assert set(ab)==set(cd)
 return dict(n=len(ab),strict=sum(map(abs,cd.values())),same=sum(ab[x]*cd[x]==1 for x in cd),lost=sum(ab[x]!=0 and cd[x]==0 for x in cd),new=sum(ab[x]==0 and cd[x]!=0 for x in cd),reverse=sum(ab[x]*cd[x]==-1 for x in cd))
def key(v):return (v['year'] if 'year' in v else v['period'],v['a'],v['b'])
def show(r):
 return {key(v):order(v['low'],v['high']) for v in r}
P=rd('pairs.csv');S=rd('services.csv');C=rd('calibration.csv');old=rd(H/'roster.csv')
M=rd(E/'unified/matrix/out/pairs.csv');prior=rd(E/'unified/matrix/out/intact.csv')
sel=lambda rule='joint5',metric='H',pct=5:[v for v in P if v['rule']==rule and v['metric']==metric and v['pct']==str(pct)]
main=show(sel());assert len(main)==110 and sum(map(abs,main.values()))==28
assert all(v['joint_target']==v['union'] for v in C if v['rule'] in ['joint5','favor24','favor48'])
match=[];stats=[];protocols=[]
for tag in ['separate5','separate2.5','joint5','favor24','favor48']:
 f=[v for v in C if v['rule']==tag]
 arg=np.array([int(v['union'])/int(v['n'])*100 for v in f])
 for yr in ['2025','2026','both']:
  rr=[v for v in S if v['rule']==tag and v['scenario']=='intact' and (v['year']==yr or yr=='both')]
  def mean(k):return np.mean([int(v[k]) for v in rr])
  stats.append(dict(rule=tag,year=yr,min_pct=arg.min(),max_pct=arg.max(),share24=np.mean([float(v['share24']) for v in f]),hits=mean('hits'),false=mean('false'),u48=mean('utility'),fp_pct=100*sum(int(v['false']) for v in rr)/3/sum(int(v['nneg']) for v in rr)))
 for metric in ['H','U48']:
  b=show(sel('joint5',metric));z=show(sel(tag,metric))
  match.append(dict(rule=tag,metric=metric,**trans(b,z)))
for task in ('R1','R2','R3'):
 met='negMAE' if task=='R3' else 'H'
 ref='joint5' if task=='R1' else 'original'
 taskcode={'R1':'KP','R2':'D5','R3':'D6'}[task]
 def use(pct):return [v for v in sel(ref,met,pct) if v['task']==task]
 def get(q,pct,runs):
  return [v for v in M if v['task']==taskcode and v['metric']==met and v['protocol']==q and v['pct']==str(pct) and v['runs']==str(runs)]
 base=show(use(5))
 for pct in [1,5,10]:
  z=show(use(pct))
  assert len(z)=={'R1':110,'R2':12,'R3':6}[task]
  if pct==5 or (pct==1 and task!='R1'):
   assert {key(v):(v['intact'],v['low'],v['high']) for v in get(ref,pct,2)}=={key(v):(v['intact'],v['low'],v['high']) for v in use(pct)}
  protocols.append(dict(task=task,change='cap'+str(pct),**trans(base,z)))
 for k in [4,'free']:
  protocols.append(dict(task=task,change='runs'+str(k),**trans(base,show(get(ref,5,k)))))
 if task=='R1':
  for tag in ['joint5_first','joint5_24h','joint1','joint10','original']:
   protocols.append(dict(task=task,change=tag,**trans(base,show(get(tag,5,2)))))
  for label in ['6','24']:
   z=show([v for v in old if v['mode']=='standard' and v['metric']=='H' and v['family']=='default' and v['notice']==label])
   protocols.append(dict(task=task,change='notice'+label,**trans(base,z)))
for metric in ['H','U48']:
 rr=[show(sel(tag,metric)) for tag in ['joint5','favor24','favor48']]
 print(metric,'all three strict same',sum(len({v[k] for v in rr})==1 and rr[0][k]!=0 for k in main))
wr('allocation',stats);wr('agreement',match);wr('sensitivity',protocols)
wire=rd(H/'wire.csv');rot=rd(H/'shifted.csv')
shifts=collections.defaultdict(dict)
for v in rot:
 shifts[v['year'],int(v['offset'])][v['name']]=int(v['H']),int(v['F'])
for v in S:
 if v['rule']!='joint5':continue
 assert shifts[v['year'],-1 if v['scenario']=='intact' else 0][v['name']]==(int(v['hits']),int(v['false']))
for v in wire:
 if v['source']!='IEM':
  assert shifts[v['year'],-1 if v['source']=='NOAA' else 0][v['name']]==(int(v['H']),int(v['F']))
cost=[];rank=[];impact=[];models=[];breaks=[]
def value(z,c):return c*z[0]-z[1] if c else z[0]
def direction(y,vals,c):
 return {(y,a,b):s(value(vals[a],c)-value(vals[b],c)) for yy,a,b in main if y==yy and a in vals and b in vals}
for c in [0,12,24,48,96,192]:
 tag='U'+str(c) if c else 'H'
 q=show(sel('joint5',tag));z={};x={}
 for y in ['2025','2026']:
  raw=direction(y,shifts[y,-1],c);actual=direction(y,shifts[y,0],c)
  z.update(raw);x.update(actual)
  rev=[]
  for (year,num),v in shifts.items():
   if y!=year:continue
   r=direction(y,v,c)
   if num>=0:rev.append(trans(raw,r)['reverse'])
   if num in [-1,0]:
    scores={name:value(a,c) for name,a in v.items()}
    best=max(scores.values())
    rank.append(dict(year=y,cost=c,scenario='archive' if num==0 else 'intact',leaders=' '.join(n for n in scores if scores[n]==best),score=best))
  impact.append(dict(year=y,cost=c,**trans(raw,actual),placements=len(rev),median_reverse=np.median(rev),max_reverse=max(rev),placements_with_reversal=sum(v>0 for v in rev)))
  if c==0:
   for name,(h,f) in shifts[y,-1].items():
    a,b=shifts[y,0][name]
    models.append(dict(year=y,name=name,H=h,F=f,gap_H=a,gap_F=b,deltaH=a-h,deltaF=b-f))
   for _,a,b in raw:
    aa,bb=shifts[y,-1][a],shifts[y,-1][b]
    h=aa[0]-bb[0];u=aa[1]-bb[1]
    if h*u>0:breaks.append(dict(year=y,a=a,b=b,hits=h,false=u,break_even=u/h))
 assert all(z[key(v)]==s(int(v['intact'])) for v in sel('joint5',tag))
 cost.append(dict(cost=c,**trans(main,q),intact_to_gap=trans(z,x)['reverse'],violations=sum(q[k]*x[k]<0 for k in x)))
wr('costs',cost);wr('leaders',rank);wr('impact',impact);wr('gap_models',models);wr('break_even',breaks)
for yr in ('2025','2026'):
 zz={k:{r['name']:(int(r['H']),int(r['F'])) for r in wire if r['year']==yr and r['source']==k} for k in ['NOAA','drop','IEM']}
 print(yr,'wire vs drop',[(name,zz['drop'][name],v) for name,v in zz['IEM'].items() if v!=zz['drop'][name]])
print('matched shares',[(v['rule'],round(v['share24'],3)) for v in stats if v['year']=='both'])
print('ok')
