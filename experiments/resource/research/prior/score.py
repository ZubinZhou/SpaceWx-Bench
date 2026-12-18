"""python score.py trial_dir fitted_dir radio_dir fresh_dir"""
from pathlib import Path
from subprocess import run
import csv,sys
demo,ent,radio,out=map(Path,sys.argv[1:])
out.mkdir()
rows=[]
for path in sorted(ent.glob('T*.csv'))+sorted(radio.glob('*.csv')):
 k=path.stem[:2] if path.parent==ent else 'T3'
 m=path.stem[2:] if path.parent==ent else path.stem
 ref='trend' if k=='T3' else 'latest'
 d=out/(k+m)
 def call(cmd,*a):run([sys.executable,'-B','experiments/certify/run.py',cmd,k,*a],check=True)
 call('compare','--data',demo/k,'--predictions',path,'--reference',ref,'--out',d)
 call('replay','--report',d,'--out',out/(k+m+'check'))
 with (d/'pairs.csv').open() as f:
  for r in csv.DictReader(f):
   s=1 if r['a']=='entry' else -1
   den=int(r['den'])
   def val(key):return int(r[key])/den
   lo,hi=sorted(s*val(t) for t in ('low','high'))
   rows.append(dict(task=k,period=r['period'],entrant=m,reference=ref,metric='hits' if k=='T2' else 'negative_MAE',entrant_score=val('full_a' if s==1 else 'full_b'),reference_score=val('full_b' if s==1 else 'full_a'),intact=s*val('intact'),low=lo,high=hi,calendar=r['calendar']))
with (out/'new.csv').open('x',newline='') as f:
 w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
print('complete',len(rows))
