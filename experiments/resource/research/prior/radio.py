# Reuse only the verified offline model loader, then read the public query schema.
from pathlib import Path
exec(Path(__file__).with_name('foundation.py').read_text().split('stats=[]; meta=[]')[0])
import csv
with (fit/'queries.csv').open() as f:rows=list(csv.DictReader(f))
assert len(rows)==5886
x=np.array([[float(r['prior'] or 'nan'),float(r['current'])] for r in rows])
idx=np.array([int(r['lead_h'])//24 for r in rows])
for name in models:
 y=np.concatenate([forecast(name,x[i:i+64],3) for i in range(0,len(x),64)])
 for i in (0,1,len(x)-2,len(x)-1):np.testing.assert_allclose(y[i],forecast(name,x[i:i+1],3)[0],atol=.001)
 with (out/(name+'.csv')).open('x',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(['id','p'])
  for i,r in enumerate(rows):w.writerow([r['id'],float(y[i,idx[i]])])
 print(name,len(y))
