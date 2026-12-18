from pathlib import Path
import subprocess,sys
w=Path.cwd()
p=(w/'prev').resolve()
repo=p/'prior/src'
paths={'chronos2':p/'aligned/chronos2.csv','matched':w/'model/matched.csv','with_bulletin':w/'model/with_bulletin.csv'}
out=w/'pairs';out.mkdir()
for a,b in [('chronos2','matched'),('with_bulletin','matched'),('chronos2','with_bulletin')]:
 def run(cmd,*args):subprocess.run([sys.executable,'-B','experiments/certify/run.py',cmd,'T3',*args],cwd=repo,check=True)
 d=out/(a+'_'+b)
 run('compare','--data',p/'prior/demo/T3','--predictions',paths[a],'--against',paths[b],'--out',d)
 run('replay','--report',d,'--out',out/(d.name+'_verify'))
print('complete')
