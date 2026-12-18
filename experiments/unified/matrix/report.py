from protocol import *
from statistics import median
from collections import defaultdict
groups=defaultdict(list)
def direction(x,s=''):
 return int(int(x[s+'low'])>0)-int(int(x[s+'high'])<0)
def pool(k,v):
 return [r for r in v if r['a'] not in ('tab','patch','text','invert','multi') and r['b'] not in ('tab','patch','text','invert','multi')] if k==6 else v
def names(v,p=''):
 a={r[k]for k in ['a','b']for r in v}
 for r in v:
  s=direction(r,p)
  if s:a.discard(r['b'] if s==1 else r['a'])
 return ' '.join(sorted(a))
keys='task period protocol metric pct runs'.split()
for x in read('out/pairs.csv'):groups[tuple(x[k]for k in keys)].append(x)
summary=[];changes=[]
for key,rows in groups.items():
 task,y,rule,k,pct,R=key
 for m in ([6,11] if task=='KP' else [4]):
  v=pool(m,rows)
  assert len(v)==m*(m-1)//2
  head=dict(**dict(zip(keys,key)),pool=m)
  dp=[(int(x['solo_high'])-int(x['solo_low'])-int(x['high'])+int(x['low']))/int(x['den']) for x in v]
  summary.append(dict(**head,pairs=len(v),solo=sum(abs(direction(x,'solo_')) for x in v),lead=sum(abs(direction(x,'lead_')) for x in v) if task=='D6' else '',strict=sum(abs(direction(x)) for x in v),reversible=sum(int(x['low'])<0<int(x['high']) for x in v),narrower=sum(d>0 for d in dp),median_gain=median(dp),solo_keep=names(v,'solo_'),keep=names(v),lead_keep=names(v,'lead_') if task=='D6' else ''))
  if rule!='original':
   for ref in (['original','joint5'] if rule.startswith('joint5_') else ['original']):
    a=pool(m,groups[(task,y,ref,k,pct,R)])
    assert len(a)==len(v)
    count=[0]*5
    for l,r in zip(a,v):
     assert (l['a'],l['b'])==(r['a'],r['b'])
     b,c=direction(l),direction(r)
     count[0 if b and b==c else 1 if b*c<0 else 2 if b else 3 if c else 4]+=1
    changes.append(dict(**head,relative_to=ref,retained=count[0],opposite=count[1],lost=count[2],added=count[3],neither=count[4],before=names(a),after=names(v)))
for file,items in [('summary',summary),('changes',changes)]:
 with open('out/'+file+'.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(items[0]));w.writeheader();w.writerows(items)
for x in summary:
 if (x['pct']=='1' and x['runs']!='2') or x['metric']=='minusF' or x['pool']==6 and x['runs']!='2' or x['metric']=='U' and x['runs']!='2':continue
 if x['protocol'] not in ('original','joint5') and x['metric']=='U':continue
 print(*(x[a] for a in keys),x['pool'],x['solo'],x['lead'],x['strict'],x['reversible'],x['keep'])

import digest  # derive matrix and alarm ranges from the generated CSVs
