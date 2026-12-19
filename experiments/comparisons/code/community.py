from join_ops import *
import statistics,io,inspect
sys.path.insert(0,str(E.parent))
from spacewx.core import read
def supplied():
 return compact(read('KP','test'))
def rebuild(keys):
 return recreate(keys,records())
def projection():
 with (local/'projection.csv').open(newline='') as f:return [tuple(v) for v in csv.reader(f)]
def lines(*ops):
 return sum(sum(bool(line.strip()) for line in inspect.getsource(fn).splitlines()) for fn in ops)
expected=supplied()
keys=[(v['issue_utc'],v['target_utc']) for v in rd(E/'resource/schedule.csv') if v['task']=='D7']
assert keys==[r[:2] for r in expected] and len(keys)==9664
with (local/'projection.csv').open('w',newline='') as h:csv.writer(h).writerows(expected)
methods={'supplied':supplied,'projection':projection,'rebuild':lambda:rebuild(keys)}
for fn in methods.values():assert fn()==expected
runs=[]
for i in range(9):
 for tag in np.roll(list(methods),i%3):
  t=time.perf_counter();v=methods[tag]();sec=time.perf_counter()-t
  assert v==expected
  runs.append(dict(route=tag,round=i+1,ms=sec*1000))
save('timings',runs)
source=E.parent/'spacewx/data/KP.zip'
stats=[]
for tag,n,files,loc in [('rebuild',sum(len(rd(p)) for p in PATHS),PATHS,lines(rebuild,records,eligible,recreate)),('supplied',len(keys),[source],lines(supplied,compact)),('projection',len(keys),[local/'projection.csv'],lines(projection))]:
 a=[v['ms'] for v in runs if v['route']==tag]
 stats.append(dict(route=tag,inputs=len(files),rows_read=n,bytes_on_disk=sum(p.stat().st_size for p in files),example_lines=loc,outputs=len(expected),median_ms=statistics.median(a),min_ms=min(a),max_ms=max(a),matched=9664))
save('community',stats)
