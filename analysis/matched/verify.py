"""Run offline with Python 3.11 and NumPy 2.2.6. No private inputs required."""
import csv,hashlib
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent
def rows(name):
 with (root/'results'/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def find(records,**kwargs):return [r for r in records if all(r[k]==str(v) for k,v in kwargs.items())]
def one(records,**kwargs):
 r,=find(records,**kwargs);return r
def equal(a,b):np.testing.assert_allclose(np.asarray(a,float),np.asarray(b,float),rtol=0,atol=1e-9)
manifest=root/'SHA256SUMS'
if manifest.exists():
 for s in manifest.read_text('utf8').splitlines():
  h,name=s.split('  ',1)
  assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h,name
def direct(tasks,names,expected,tag):
 totals=np.array([[v[z] for z in names] for v in tasks],float)
 n=np.array([v['n'] for v in tasks],int);year=np.array([v['year'] for v in tasks],int)
 assert n.sum()==int(expected['n' if tag==2 else 'n_dates']) and len(n)==int(expected['blocks'])
 rng=np.random.default_rng(20261219+100*tag+int(expected['days']))
 w=[]
 for y in np.unique(year):
  m=(year==y).sum()
  w.append(rng.multinomial(m,np.repeat(1./m,m),size=20000))
 W=np.column_stack(w)
 avg=np.vstack([totals.sum(0)/n.sum(),(W@totals)/(W@n)[:,None]])
 if tag==2:avg=np.sqrt(avg)
 loss=avg[:,0]-avg[:,1]
 z=loss[1:]-loss[1:].mean()
 lo,hi=np.quantile(z,[.025,.975])
 p=min(1.,2*(1+min((z<=loss[0]).sum(),(z>=loss[0]).sum()))/(len(z)+1))
 equal([loss[0],loss[0]-hi,loss[0]-lo,p,*np.quantile(loss[1:],[.025,.975])],[expected[k] for k in ['contrast','lo','hi','p','percentile_lo','percentile_hi']])
for r in rows('d2_direct'):
 x=find(rows('d2_blocks'),days=r['days'])
 tag=r['scope']
 if tag!='all':x=[v for v in x if (tag[-4:]==v['year'])!=tag.startswith('without')]
 direct(x,['older_tree','newer_ridge'],r,2)
 equal(float(r['freshness'])-float(r['model']),r['contrast'])
print('D2: 21 paired contrasts, intervals and p-values')
for r in rows('d6_paired'):
 x=find(rows('d6_blocks'),days=r['days'],lead=r['lead'])
 if r['year']!='all':x=find(x,year=r['year'])
 direct(x,[r['a'],r['b']],r,6)
fits=[]
for r in rows('d6_selection'):
 h,m,t=r['lead'],r['model'],r['target']
 q=rows('fit_'+m+'_'+h+'_'+t)
 fits+=q
 opt={v:np.mean([float(z['val_mae']) for z in find(q,option=v)]) for v in {i['option'] for i in q}}
 assert len(opt)==3 and min(opt,key=opt.get)==r['option']
 equal(opt[r['option']],r['validation'])
 test=find(rows('d6_seeds'),lead=h,model=m,target=t)
 equal(np.mean([float(z['test']) for z in test]),r['test_mae'])
 equal(r['test_mae'],one(rows('d6_scores'),lead=h,year='all')[m+'_'+t])
assert len(fits)==126
print('D6: 126 fit records, 18 selections, seed means and all paired intervals')
scope=find(rows('r1_summary'),scope='all')
C=one(scope,service='Combined')
for s in scope:
 h,f=int(s['hits']),int(s['false_hours']);equal(48*h-f,s['U48'])
 k=s['service'];cal=one(rows('r1_calibration'),year='both',lead='both',model=k)
 bins=find(rows('r1_bins'),year='both',lead='both',model=k)
 n=sum(int(r['n']) for r in bins);rate=sum(int(r['pos']) for r in bins)/n
 rel=sum(int(r['n'])*(float(r['forecast'])-float(r['observed']))**2/n for r in bins)
 res=sum(int(r['n'])*(float(r['observed'])-rate)**2/n for r in bins)
 equal([rel,res,rate,rate*(1-rate)+rel-res+float(cal['within'])],[cal['reliability'],cal['resolution'],cal['rate'],s['brier']])
 if k=='Combined':continue
 for subset in ['all','Kp7+']:
  q=one(rows('r1_overlap'),baseline=k,scope=subset)
  for x,y,col in [(0,1,'added'),(1,0,'lost'),(1,1,'shared'),(0,0,'neither')]:
   counts=find(rows('r1_threeway'),**{k:x,'Combined':y,'scope':'all'})
   equal(sum(int(r['n' if subset=='all' else 'strong']) for r in counts),q[col])
 equal((f-int(C['false_hours']))/(h-int(C['hits'])),one(rows('r1_overlap'),baseline=k,scope='all')['break_even'])
for r in rows('r1_census'):
 key={k:r[k] for k in ('year','design','baseline','metric')}
 for exact in [True,False]:
  hist=find(rows('r1_multiplicities' if exact else 'r1_frequency'),**key)
  total=sum(int(q['count']) for q in hist)
  ref=r if exact else one(rows('r1_stress'),**key)
  equal(total,r['masks'] if exact else 20000)
  v=[int(q['value']) for q in hist];p=[int(q['count']) for q in hist]
  equal([min(v),max(v)],[ref[z] for z in (['low','high'] if exact else ['min_sample','max_sample'])])
  equal([sum(n for n,z in zip(p,v) if np.sign(z)==m)/total for m in [1,0,-1]],[ref[z] for z in ['positive','tie','negative']])
print('R1: event intersections, break-even credits, Brier identity and full/sampled frequencies')
for r in rows('rebuild_scores')+rows('rebuild_panels'):
 target=r.get('reference',r.get('pinned'))
 equal([r['adapter'],r['csv']],[target]*2)
assert sum(int(r['inputs']) for r in rows('rebuild_scores'))==251
print('D1-D3: 251 inputs, 4 panels and 3 task scores. Aggregate audit passed.')


if not __debug__:raise RuntimeError("Use normal Python with assertions enabled.")
for r in rows('r1_census'):
 if r['design']=='up_to_two':
  ref=one(list(csv.DictReader((root.parent/'primary/results/gap_margins.csv').read_text(encoding='utf-8-sig').splitlines())),task='R1',year=r['year'],fit='pooled',metric=r['metric'],a='Combined',b=r['baseline'])
  equal([r['intact'],r['low'],r['high']],[ref[k] for k in ('intact','exact_low','exact_high')])
  if r['metric']=='U': print(r['year'],r['baseline'],r['masks'],'masks, positive %.2f%%'%(float(r['positive'])*100),'range',r['low'],r['high'])
print('D2 older LightGBM minus newer ridge (nT)',*[round(float(rows('d2_direct')[0][k]),4) for k in ['contrast','lo','hi','p']])
for r in find(rows('r1_overlap'),scope='all'):print(r['baseline'],'shared',r['shared'],'gained',r['added'],'lost',r['lost'])
print('D6 change MAE (sfu), ridge / CNN-LSTM / LSTM',*[round(float(rows('d6_scores')[0][k+'_change']),3) for k in ['ridge','cnn','lstm']])
