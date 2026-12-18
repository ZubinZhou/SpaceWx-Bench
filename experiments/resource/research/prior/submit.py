"""From a clean public checkout: python submit.py fresh_dir"""
import csv,sys,subprocess as sp
from pathlib import Path
root=Path(sys.argv[1]).resolve()
root.mkdir()
def call(*args):
 sp.run([sys.executable,'-B','experiments/certify/run.py',*args],check=True)
for task,ref,n in [('T1','linear',29868),('T2','latest',8869),('T3','trend',5886)]:
 d=root/task
 call('prepare',task,'--out',d)
 with (d/'queries.csv').open() as f:rows=list(csv.DictReader(f))
 assert len(rows)==len(set(r['id'] for r in rows))==n
 with (root/(task+'.csv')).open('x',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['id','p'])
  for r in rows:
   if task=='T1':p=.75*float(r['native'])+.25*(float(r['bulletin_kp'])>=5)
   if task=='T2':
    v=[float(r['value_'+str(i)]) for i in range(4) if r['value_'+str(i)]]
    p=sum(v)/len(v) if v else .05
   if task=='T3':p=.75*float(r['current'])+.25*float(r['forecast'])
   w.writerow([r['id'],p])
 call('compare',task,'--data',d,'--predictions',root/(task+'.csv'),'--reference',ref,'--out',root/(task+'report'))
 call('replay',task,'--report',root/(task+'report'),'--out',root/(task+'replay'))
 print(task,n,'OK',flush=True)
