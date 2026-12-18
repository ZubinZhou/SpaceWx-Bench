from pathlib import Path
import sys
src=Path.cwd().resolve()
sys.path[:0]=[str(src/'experiments/neural'),str(src)]
import train as tr
import compare as c
from experiments.controls.controlled import controlled_split
tr.torch.set_num_threads(1)
tr.torch.set_num_interop_threads(1)
out=Path(sys.argv[1])
out.mkdir()
for k in ['D5','KP','D4']:
 s=controlled_split(k)
 ds=tr.load_dataset(k)
 dest=out/k/s.fold
 dest.mkdir(parents=True)
 tr.save(dest/'split.json',s.audit())
 for m,seeds in c.roster(k).items():
  for seed in seeds:
   with tr.threadpool_limits(limits=1):tr.train_one(k,s,m,seed,dest,tr.sha(dest/'split.json'))
 costs=[];choices=[]
 P=c.collect(out/k,s,costs,choices)
 scores=[]
 for panel,rows in sorted(c.panels(k,ds,[s]).items()):
  scores.extend(dict(task=k,panel=panel,**r) for r in c.aggregate(k,rows,P))
 for name,table in [('scores',scores),('cost',costs),('choices',choices)]:c.write(out/k/(name+'.csv'),table)
 print(k,len(costs),len(scores),flush=True)
print('complete')
