from base_exp import *
from factorial import get,models
sys.path.insert(0,str(E/'certify'))
import tasks as t
def gap(key,y,files):
 rows=[v for v in rd(E/'unified/matrix/out/files.csv') if v['period']==y and v['task']==key]
 assert [v['file'] for v in rows]==list(files)
 task='R1' if key=='KP' else 'R2'
 return next(list(map(int,v['gap_ids'].split())) for v in rd(E/'findings/archive.csv') if v['year']==y and v['task']==task)
