"""Derive a compact set of cross-task comparisons using only the exported tables."""
from pathlib import Path
import csv,itertools,statistics as st
def load(k):
 with (Path('out')/(k+'.csv')).open(encoding='utf8',newline='') as g:return list(csv.DictReader(g))
def save(k,data):
 with (Path('out')/(k+'.csv')).open('w',newline='',encoding='utf8') as g:
  w=csv.DictWriter(g,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def sign(r,s=''):return int(int(r[s+'low'])>0)-int(int(r[s+'high'])<0)
def pool(r):return not ({r['a'],r['b']}&{'invert','patch','multi','text','tab'})
v=load('pairs');summary=load('summary')
a=[]
for task,m,score in [('KP',6,'H'),('KP',11,'H'),('D5',4,'H'),('D6',4,'negMAE'),('KP',6,'U'),('KP',11,'U'),('D5',4,'minusF')]:
 for p in (['original','joint5'] if task=='KP' else ['original']):
  for pct in ([5,1] if p=='original' else [5]):
   for run in ['2','4','free']+(['9/4','archive'] if task=='KP' and pct==5 else []):
    def filt(r):
     return r['task']==task and r['protocol']==p and r['metric']==score and r['pct']==('0' if run=='archive' else str(pct)) and r['runs']==(run if run!='9/4' else '9' if r['period']=='2025' else '4')
    z=[r for r in v if filt(r) and (m!=6 or pool(r))]
    s=[r for r in summary if filt(r) and int(r['pool'])==m]
    assert len(z)==m*(m-1)//2*(1 if task=='D6' else 2)
    def num(k):return sum(int(r[k]) for r in s)
    assert num('strict')==sum(bool(sign(r)) for r in z)
    for r in z:
     if task=='D6':assert sign(r)==sign(r,'lead_')
    gain=[(int(r['solo_high'])-int(r['solo_low'])-int(r['high'])+int(r['low']))/int(r['den']) for r in z]
    a.append(dict(task=task,models=m,score=score,protocol=p,pct=pct if run!='archive' else '',runs=run,pairs=len(z),separate=num('solo'),lead=num('lead') if task=='D6' else '',shared=num('strict'),tie_only=len(z)-num('strict')-num('reversible'),reversals=num('reversible'),narrower=num('narrower'),median_width_reduction=st.median(gain),retained_by_window='/'.join(str(len(x['keep'].split())) for x in s)))
save('matrix',a)
for r in a:
 if r['runs'] in ('2','free') and r['pct']==5:print(*r.values())
# Independent compact drift report at the level of negative UTC bins.
data=load('alarm')
rows=[]
for k in ['original','joint5','joint1','joint10']:
 for y in ['2024','2025','2026']:
  v=[r for r in data if r['period']==y and r['protocol']==k and r['task']=='KP']
  assert len(v)==11
  for r in v:assert int(r['alert24'])+int(r['alert48'])-int(r['both'])==int(r['union'])==int(r['false'])//3
  rates=[float(r['pct']) for r in v]
  rows.append(dict(protocol=k,period=y,negative_bins=v[0]['negative'],lowest_pct=min(rates),median_pct=st.median(rates),highest_pct=max(rates)))
save('drift',rows)
