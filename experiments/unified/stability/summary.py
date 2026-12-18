from pathlib import Path
import csv,itertools as it,collections as co,statistics as st
out=Path('out')
def read(s):
 with (out/(s+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(s,rows):
 with (out/(s+'.csv')).open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def key(x):return tuple(x[k] for k in ('year','a','b'))
def rule(x):return tuple(x[k] for k in ('group','credit','runs','cost'))
def state(x,sign):
 m=int(x['margin'])*sign
 return 'same' if m>0 else 'opposite' if m<0 else 'both' if int(x['low'])<0<int(x['high']) else 'tie'
rules=list(it.product(('3','24'),('any','first'),('2','4','free'),('0','24','48','96')))
data=read('grid');ref={key(x):x for x in data if rule(x)==rules[0] and int(x['margin'])}
extra={k:x for k,x in ref.items() if not int(x['solo'])}
assert len(extra)==15 and len(ref)==28
def rows():
 omit=read('omit');summary=[];sensitive=[]
 for par in rules:
  g=[x for x in data if rule(x)==par]
  assert len(g)==110
  c=co.Counter()
  for x in g:
   if key(x) in ref:
    tar=ref[key(x)];s=state(x,int(tar['margin']))
    c[s]+=1
    if key(x) in extra:c['extra_'+s]+=1
    sensitive.append(dict(**x,extra=int(key(x) in extra),state=s))
  keep=[]
  for y in ['2025','2026']:
   pool={x[k] for x in g for k in ['a','b']};pool.difference_update(x['b'] if int(x['margin'])>0 else x['a'] for x in g if x['year']==y and int(x['margin']));keep.append(' '.join(sorted(pool)))
  summary.append(dict(zip(['group','credit','runs','cost'],par),ind=sum(int(x['solo'])!=0 for x in g),strict=sum(int(x['margin'])!=0 for x in g),**{p+k:c[p+k] for p in ('','extra_') for k in ('same','opposite','tie','both')},**{'lead'+str(n):sum(abs(int(x['margin']))>=n for x in g) if par[-1]=='0' else '' for n in [1,2,3]},keep25=keep[0],keep26=keep[1]))
 save('summary',summary);save('tracking',sensitive)
 for x in summary:
  if x['cost']=='0' or (x['runs']=='2' and x['group']=='3' and x['credit']=='any'):print(*list(x.values())[:17])
 track=[]
 for k,x in ref.items():
  r=[z for z in sensitive if key(z)==k]
  c=[u for u in omit if key(u)==k];assert c
  count=lambda r:sum(a['state']=='same' for a in r)
  track.append(dict(year=k[0],winner=x['a' if int(x['margin'])>0 else 'b'],loser=x['b' if int(x['margin'])>0 else 'a'],extra=int(k in extra),margin=abs(int(x['margin'])),kept12=count([a for a in r if a['cost']=='0']),kept48=count(r),omissions=len(c),sensitive=sum(int(u['remaining'])<=0 for u in c),minimum=min(int(u['remaining']) for u in c)))
 save('edges',track)
 for s in [1,0]:
  z=[x for x in track if x['extra']==s]
  print('extra?',s,len(z),'all 12,all 48,all omit',sum(x['kept12']==12 for x in z),sum(x['kept48']==48 for x in z),sum(x['minimum']>0 for x in z),'worst',min(x['minimum'] for x in z))
def compare():
 ms=read('methods');samp=read('samples');o=[]
 for k,r in it.product(('H','U'),('2','4','free')):
  rows=[x for x in ms if x['runs']==r and x['metric']==k]
  assert len(rows)==110
  def count(p,fn):return sum(fn(int(x[p+'low']),int(x[p+'high'])) for x in rows)
  strict=lambda l,u:l>0 or u<0
  flip=lambda l,u:l<0<u
  a={p or 'exact':count(p+'_' if p else '',strict) for p in ['ind','basic','bound','']+(['span','segment'] if r=='2' else [])}
  ss=co.Counter()
  for x in samp:
   if x['runs']==r and x['metric']==k:ss[x['B'],x['seed']]+=int(flip(int(x['sample_low']),int(x['sample_high'])))
  row=dict(metric=k,runs=r,**a,flips=count('',flip),greedy=count('greedy_',flip),greedy_exact=sum(x['greedy_low']==x['low'] and x['greedy_high']==x['high'] for x in rows))
  for b in ('100','1000','10000'):
   v=[v for (n,s),v in ss.items() if n==b];assert len(v)==20
   row['mean'+b]=st.mean(v);row['min'+b]=min(v);row['max'+b]=max(v)
  o.append(row);print(*row.values())
 save('algorithms',o)
def days():
 v=read('d5_pairs')
 for m in ('H','minusF'):
  sets=[[x for x in v if x['metric']==m and x['variant']==k] for k in ('published','full','matched','entrant')]
  print(m)
  for a in sets:print(sum(bool(int(x['margin'])) for x in a),sum(int(x['low'])<0<int(x['high']) for x in a),sum(any(x[k]!=y[k] for k in ('low','high')) for x,y in zip(a,sets[-1])))
if __name__=='__main__':rows();compare();days()
