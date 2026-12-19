from fractions import Fraction as Q
import csv,itertools
from pathlib import Path
def load(f):return list(csv.DictReader(open(f)))
base=load('gap_models.csv')
leaders=load('leaders.csv')
records=[]
for y in ['2025','2026']:
 for scope in ['intact','archive']:
  for silence in [False,True]:
   pre='gap_' if scope=='archive' else ''
   S={r['name']:(int(r[pre+'H']),int(r[pre+'F'])) for r in base if r['year']==y}
   if silence:S['silence']=(0,0)
   cuts=sorted({Q(0)}|{Q(f-g,h-k) for (h,f),(k,g) in itertools.combinations(S.values(),2) if h!=k and (f-g)*(h-k)>0})
   def best(x):
    u={n:h*x-f for n,(h,f) in S.items()}
    return ' '.join(n for n in S if u[n]==max(u.values()))
   if not silence:
    for r in leaders:
     if r['year']==y and r['scenario']==scope and int(r['cost'])>0:assert best(int(r['cost']))==r['leaders']
   last=None
   for x,z in zip(cuts,cuts[1:]+[cuts[-1]+1]):
    top=best((x+z)/2)
    if top!=last:
     records.append(dict(year=y,scenario=scope,include_silence=int(silence),from_cost=float(x),tie_at_cost=best(x),leader_above=top))
     last=top
with open('frontier.csv','w',newline='') as f:
 w=csv.DictWriter(f,list(records[0]));w.writeheader();w.writerows(records)
