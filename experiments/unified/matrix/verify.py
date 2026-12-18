from protocol import *
root=Path('out')
def key(x):return tuple(x[k] for k in 'task period protocol metric pct runs a b'.split())
data=read(root/'pairs.csv');g={key(x):x for x in data}
assert len(g)==len(data)==4212
rev=read('reverse.csv');assert len({key(x) for x in rev})==len(rev)==3772
for r in rev:
 x=g[key(r)]
 assert all(x[k]==v for k,v in r.items()),(r,x)
print('reverse',len(rev))
def old(task,y,tag,k,pct,run,r):
 a,b=r['a'],r['b']
 i,j=map(int,(r['low'],r['high']))
 z=(task,y,tag,k,str(pct),str(run))
 if z+(a,b) not in g:a,b=b,a;i,j=-j,-i
 x=g[z+(a,b)]
 assert (i,j)==(int(x['low']),int(x['high'])),(r,x)
 return x
ct0=0
for r in read(ex/'certify/tables/pairs.csv'):
 if r['rule'] not in ('continuous-any-5','default'):continue
 x=old(r['task'],r['period'],'original','negMAE' if r['task']=='D6' else 'H',5,2,r)
 assert r['calendar']==x['calendar'] and r['den']==x['den']
 ct0+=1
print('original',ct0)
ct1=0
for r in read(ex/'reliability/tables/kp1/pairs.csv'):
 if r['credit']!='any':continue
 if r['set']=='archive':old('KP',r['year'],'original',r['key'],0,'archive',r)
 elif r['set']=='budget' and r['cap'] in ['33','27'] and int(r['cap'])==(33 if r['year']=='2025' else 27):
  old('KP',r['year'],'original',r['key'],5,r['runs'],r)
 else:continue
 ct1+=1
print('archive and budgets',ct1)
ct2=0
for r in read(ex/'reliability/tables/model1/pairs.csv'):
 if not r['rule'].endswith('-5'):continue
 old('KP',r['period'],'original'+('_first' if 'first' in r['rule'] else ''),r['key'],5,2,r)
 ct2+=1
print('expanded',ct2)
assert (ct0,ct1,ct2)==(48,240,440)
for r in read(ex/'reliability/tables/audit1/states.csv'):
 if r['rule']=='quiet24-any-5':old('KP',r['period'],'original_24h','H',5,2,r)
def archive():
 tests,stats,cov,cals=setup()
 n=0
 for t in tests:
  if not t.archive:continue
  # Independent selection of the first surviving option. No event score cache.
  d=t.events.st.d
  vals=[];masks=read(ex/'reliability/tables/kp1/rotations.csv')
  family={r['ids'] for r in masks if r['year']==t.period and r['credit']=='any' and r['family']=='archive'}
  assert family==set(map(ids,t.archive))
  for mask in t.archive:
   eligible=(d.ids>=0)&~np.isin(d.ids,mask)
   ranks=np.where(eligible.any(1),eligible.argmax(1),4)
   alerts=d.p[np.arange(2*d.t),ranks].reshape(2,d.t,d.m)>np.array(t.q)[:,None,:]
   f=3*alerts.any(0)[d.y[:d.t]==0].sum(0)
   h=sum(np.any(alerts[0,x[:5]],0)|np.any(alerts[1,x[:13]],0) for x in t.events.groups)
   vals.append([h,48*h-f])
  for j,k in enumerate(['H','U']):
   v=np.array(vals)[:,j,:]
   for i,l in pairs(range(d.m),2):
    x=g[('KP',t.period,t.rule,k,'0','archive',d.models[i],d.models[l])]
    diff=v[:,i]-v[:,l]
    assert (diff.min(),diff.max(),v[:,i].min()-v[:,l].max(),v[:,i].max()-v[:,l].min())==tuple(int(x[c]) for c in ['low','high','solo_low','solo_high'])
    n+=1
 assert n==440;print('independent archive',n)
archive()
# validate monotonicity
for r in data:
 if r['runs']=='archive':continue
 for pct,R in [(5,r['runs']),(r['pct'],'free'),(r['pct'],'4')]:
  if R=='4' and r['runs']!='2':continue
  x=g.get(key(dict(r,pct=str(pct),runs=R)))
  if x:assert int(x['low'])<=int(r['low'])<=int(r['high'])<=int(x['high'])
print('OK')
