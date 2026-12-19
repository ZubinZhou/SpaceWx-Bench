from base_exp import *
sys.path.insert(0,str(B))
import service as sv
f=sv.t.flare;data=f.source()
q=f.thresholds(data['panels']['val'],len(f.NAMES),5)
results=[]
for yr in ['2025','2026']:
 days=data['panels'][yr];files=f.Daily(yr,days,f.NAMES,q).calendar.files
 for scenario,lost in [('intact',set()),('unmatched',{files[j] for j in sv.gap('D5',yr,files)})]:
  records=[]
  for day,d in days.items():
   if d['y'] is None:continue
   for j,(cy,issue,links,rows) in enumerate(d['rows']):
    assert j==cy
    mask=sum(1<<i for i,(_,n) in enumerate(links) if n in lost)
    v,p=rows[mask]
    records.append((day,j,d['y'],v[j],f.options(d,lost,4)[j,0],all(b is None for b in v)))
  for cy in range(3):
   a=[x for x in records if x[1]==cy]
   dates,_,y,p,latest,none=[np.array(x) for x in zip(*a)]
   p=p.astype(float);ok=np.isfinite(p)
   np.testing.assert_array_equal(p[ok],latest[ok])
   err=np.column_stack([(np.nan_to_num(p)-y)**2,(latest-y)**2,(np.where(none,0,latest)-y)**2])
   pt,sd,n=boot(dates,err);lo,hi=ci(sd[:,0]-sd[:,1])
   results.append(dict(year=yr,scenario=scenario,cycle=cy,n=len(y),missing=(~ok).sum(),missed_positive=y[~ok].sum(),no_edition=none.sum(),available_only=err[ok,0].mean(),zero=pt[0],carry_zero=pt[2],carry_prior=pt[1],gain=pt[0]-pt[1],lo=lo,hi=hi))
save('zero_rule',results)
if not (local/'D4_fixed_score.npz').exists():sys.exit(0)
from spacewx.core import read
obs={v['target_utc']:float(v['kp_thirds']) for part in ['data','data-2026'] for v in rd(E/'kp'/part/'observations.csv')}
s=sv.get('D4')[1][0].test
pred=np.load(local/'D4_fixed_score.npz')['test']
out=[]
for year in ['2025','2026']:
 idx=(s.group=='header/2') & (s.target.astype('U4')==year)
 row=next(v for v in rd(HERE.parent/'matrix.csv') if v['task']=='D4' and v['panel'].startswith(year))
 target=s.target[idx];kp=np.array([obs[u] for u in target])
 err=(pred[idx]-(kp[:,None]>=15))**2
 np.testing.assert_allclose(err.mean(0),[float(row[m]) for m in sv.models])
 for label,mask in [('strong',kp>=21),('moderate',(kp>=15)&(kp<21)),('negative',kp<15)]:
  a=err[mask];u=a.mean(0)
  out.append(dict(year=year,condition=label,n=len(a),days=len(set(target[mask].astype('U10'))),**dict(zip(sv.models,u)),gain=u[0]-u[2],contribution=(u[0]-u[2])*len(a)/len(kp)))
save('extreme_d4',out)
