import os,sys,csv
from pathlib import Path
import numpy as np
ex=Path(os.environ['EXPERIMENTS'])
sys.path.insert(0,str(ex/'certify'))
import interface
q=interface.splits('D5')[1]
a=np.load('refit.npz')['entrant']
assert len(a)==len(q)
Path('aligned').mkdir(exist_ok=True)
for j,n in enumerate(['ridge','boost','mlp']):
 with open('aligned/'+n+'.csv','w',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['id','p'])
  w.writerows((r['id'],repr(float(v))) for r,v in zip(q,a[:,j]))
