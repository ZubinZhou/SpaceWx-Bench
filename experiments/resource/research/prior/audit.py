"""Run from checkout root: python audit.py fresh-directory (Linux x64)."""
import os,sys,shutil,subprocess as sp
from pathlib import Path
ex=Path('experiments').resolve()
d=Path(sys.argv[1]).resolve()
d.mkdir()
os.environ.update(EXPERIMENTS=str(ex),OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
for path,names in [('time','blocks.py weighted.cpp'),('matrix','engine.cpp protocol.py reverse.py PLAN.md'),('transfer','kpcheck.py commoncheck.py P1.md'),('scope','panels3.py peak.csv')]:
 for f in names.split():shutil.copyfile(ex/'unified'/path/f,d/f)
for k in ['engine','weighted']:
 sp.run(['g++','-O3','-std=c++17','-fPIC','-shared','-D__declspec(x)=',k+'.cpp','-o',k+'.dll'],cwd=d,check=True)
sp.run([sys.executable,ex/'certify/options/export.py','options'],cwd=d,check=True)
f=d/'blocks.py'
guard='assert t.cap == t.n // 20'
assert f.read_text().count(guard)==1
f.write_text(f.read_text().replace(guard,'assert t.cap in (t.n//20,t.n//40)'))
os.chdir(d)
sys.path.insert(0,str(d))
import blocks as b
from blocks import np,day,read,write,copy,ThreadPoolExecutor
prior={(r['task'],r['period'],r['metric'],r['a'],r['b']):r for r in read(b.scope/'pairs.csv') if r['pct']=='5' and r['runs']=='2'}
core={(r['task'],r['period'],r['metric'],r['a'],r['b']):r for r in read(ex/'unified/time/out/blocks.csv') if r['length']=='27'}
records=[]; sensitivity=[]
for t in b.all_tasks():
 m=t.core
 cal=t.events.st.d.target if t.code=='T1' else sorted(b.flare.source()['panels'][t.period]) if t.code=='T2' else [x for x,_ in t.rules['files']]
 n=(day(max(cal))-day(min(cal))).days+1
 dates=[day(min(cal))+b.timedelta(days=i) for i in range(n)]
 for tag in dict(T1=['H','Brier','U48'],T2=['H','Brier'],T3=['MAE','MSE'])[t.code]:
  u,_,den=t.metrics[tag]
  idx=np.array([(day(cal[int(a.label)] if tag=='Brier' and t.code=='T1' else a.label)-dates[0]).days for a in u])
  info=dict(task=t.code,period=t.period,metric=tag)
  strict=[]
  for i,j in b.pairs(range(m),2):
   r=prior[t.code,t.period,tag,t.names[i],t.names[j]]
   if r['state'] in ['a','b']:strict.append((i,j) if r['state']=='a' else (j,i))
  for year in (['2024','2025','2026'] if t.code=='T3' else [t.period]):
   info['period']=year
   mask=np.array([x.isoformat()[:4]==year and '02-03'<=x.isoformat()[5:]<=('09-27' if t.code=='T3' else '09-30') and x.isoformat()[5:]!='02-29' for x in dates])
   assert mask.sum()==(237 if t.code=='T3' else 240)
   units=[a for a,q in zip(u,idx) if mask[q]]
   norm=1 if den==1 else den//len(u)*len(units)
   obj=copy(t);obj.names=t.names[:m]
   D,base=b.raw(obj,[b.tasks.unit(a.keys,a.v[:,:m],a.label) for a in units],m)
   cap=11 if t.code=='T3' else 24
   for i,j in b.pairs(range(m),2):
    def run(x,y):
     v,lost=b.solve(t,D[:,:,x]-D[:,:,y],cap,2)
     v+=base[x]-base[y]
     replay=sum(a.v[sum(1<<l for l,k in enumerate(a.keys) if k in lost)] for a in units)
     assert replay[x]-replay[y]==v
     return v/norm,' '.join(map(str,lost))
    lo,L=run(i,j);hi,H=run(j,i)
    records.append(dict(**info,a=t.names[i],b=t.names[j],units=len(units),low=lo,high=-hi,min_files=L,max_files=H))
  info['period']=t.period
  if not strict:continue
  W=b.design(min(cal),max(cal))[1:1000]
  # Half the file allowance, identical weights. Keep physical versions fixed.
  for cap in [t.cap,t.cap//2]:
   obj=copy(t);obj.cap=cap
   G,run=b.optimizer(obj,u,idx,W,m)
   with ThreadPoolExecutor(5) as pool:S=dict(zip(strict,pool.map(run,strict)))
   b.verify(obj,u,idx,W,m,S,0)
   for (i,j),a in S.items():
    key=t.code,t.period,tag,t.names[i],t.names[j]
    count=int((a>0).sum())
    if cap==t.cap:assert count==int(core[key]['strict_a'])
    sensitivity.append(dict(**info,a=t.names[i],b=t.names[j],cap=cap,retained=count,tie=int((a==0).sum()),draws=len(W)))
  print(info,flush=True)
write('months',records);write('sensitivity',sensitivity)
