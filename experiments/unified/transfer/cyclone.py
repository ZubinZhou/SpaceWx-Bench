from commoncheck import *
import io
from datetime import datetime,timedelta
ext=ex/'reliability/external'
sys.path.insert(0,str(ext))
import fit as epfit
root=Path(os.environ.get('EP_DIR','.'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for k,v in json.loads((ext/'pins.json').read_bytes()).items():
 if k.startswith(('EP','reference/models')):assert sha(root/k)==v
assert sha(root/'tracks.csv')=='843f32cc4e71e4212a94ab4f1037fa8f9219b54bd883133f11872bd806a316a5'
tracks=loadrows(root/'tracks.csv');ep=loadrows(root/'EP.csv');co=loadrows(root/'EP-coverage.csv')
bt=defaultdict(lambda:defaultdict(set))
for r in tracks:
 if '/bep' in r['file']:bt[r['file'][6:14]][r['date']].add((int(r['wind']),r['state']))
def best(s,u):
 v=bt[s].get(u,set())
 if len(v)==1:
  w,cat=next(iter(v))
  if cat in ['TS','HU','TD','SS','SD']:return w
def shift(u,h):return (datetime.strptime(u,'%Y%m%d%H')+timedelta(hours=h)).strftime('%Y%m%d%H')
def storm(r):return r['id'][:8]
def first(s):
 for u in sorted(bt[s]):
  if (best(s,u) or 0)>=64:
   prev=best(s,shift(u,-6))
   return u,prev!=None and prev<64
 return '',False
names=['latest','mean','ridge','trees']
def run():
 result=[];annual=[];audit=[];services=[];loo=[];cal=[];coverage=[]
 for m in json.loads((root/'reference/models.json').read_bytes()):
  if m['task']!='EP' or 'hash' not in m:continue
  y=str(m['year']);meta=dict(period=y)
  yrs=[r['year'] for r in co if int(r['year'])<=int(y)-2 and r['last']<y+'-01-01' and int(r['used'])>=100][-2:]
  assert yrs==m['training']
  train=[r for r in ep if r['year'] in yrs];rows=[r for r in ep if r['year']==y];n=len(rows)
  assert m['n']==len(train) and n==m['test']
  p=epfit.learn(train,[{k:v for k,v in r.items() if k!='y'} for r in rows])
  buf=io.BytesIO();np.save(buf,p,allow_pickle=False);assert hashlib.sha256(buf.getvalue()).hexdigest()==m['hash']
  ls=np.array([int(r['lead']) for r in rows])
  z=np.array([float(r['y']) for r in rows])
  for i,r in enumerate(rows):assert best(storm(r),r['target'])==z[i] and shift(r['id'][9:],int(ls[i]))==r['target']
  mean={h:np.mean([float(r['y']) for r in train if r['lead']==str(h)]) for h in (12,24)}
  pred=np.concatenate([p,np.array([mean[h] for h in ls])[None,:,None]*np.ones((1,1,4))]);assert np.isfinite(pred).all()
  keys=sorted({(r['lane'],int(r['pos'])-k) for r in rows for k in range(3)})
  cuts=[i for i,(a,b) in enumerate(keys) if i and keys[i-1]!=(a,b-1)]
  lookup={k:i for i,k in enumerate(keys)}
  q=np.array([lookup[r['lane'],int(r['pos'])] for r in rows])
  t=tasks.finish('EP',y,names,[a+'@'+str(b) for a,b in keys],[str(b) for a,b in keys],cuts,[],None)
  stamps={}
  for j,r in enumerate(rows):
   for k in range(3):
    dt=shift(r['id'][9:],-12*k);assert stamps.setdefault(q[j]-k,dt)==dt
  for i,k in enumerate(t.files):cal.append(dict(**meta,id=i,key=k,nominal=stamps[i],cut_before=int(i in cuts)))
  storms=sorted(s for s in bt if s.endswith(y))
  assert len(storms)*2==int(next(r for r in co if r['year']==y)['source_files'])
  elig={};neg=defaultdict(list)
  for j,r in enumerate(rows):
   if z[j]<64:neg[storm(r),r['target']].append(j)
  for s in storms:
   tm,good=first(s);part=[j for j,r in enumerate(rows) if storm(r)==s];a=[j for j in part if good and rows[j]['target']==tm]
   assert len(a)==len(set(ls[a]))<=2
   if a:elig[s]=a
   audit.append(dict(**meta,storm=s,n12=sum(ls[part]==12),n24=sum(ls[part]==24),first64=tm,prev_below=int(good),usable12=int(12 in ls[a]),usable24=int(24 in ls[a]),alert12=' '.join(np.array(names)[p[0,j]>=64].tolist()) if (j:=next((l for l in a if ls[l]==12),None))!=None else '',alert24=' '.join(np.array(names)[p[0,j]>=64].tolist()) if (j:=next((l for l in a if ls[l]==24),None))!=None else ''))
  paired={s:a for s,a in elig.items() if len(a)==2}
  coverage.append(dict(**next(r for r in co if r['year']==y),training=' '.join(yrs),storms=len(storms),ever=sum(bool(first(s)[0]) for s in storms),onsets=sum(first(s)[1] for s in storms),n12=sum(ls==12),n24=sum(ls==24),has12=sum(12 in ls[a] for a in elig.values()),has24=sum(24 in ls[a] for a in elig.values()),any=len(elig),both=len(paired),negative=len(neg)))
  def unit(s,a,metric):
   ind=sorted(set(k for j in a for k in range(q[j]-2,q[j]+1)))
   z0=np.arange(1<<len(ind));scores=[]
   for j in a:
    pat=sum(((z0>>ind.index(q[j]-k))&1)<<k for k in range(3))
    score=pred[pat,j]
    scores.append(-np.rint(abs(score-z[j])*1e7).astype('i8') if metric=='negMAE' else (score>=64).astype('i8'))
   v=np.sum(scores,axis=0) if metric in ['negMAE','repeats'] else np.max(scores,axis=0)
   return tasks.unit(ind,v,s)
  subset=sorted(j for a in elig.values() for j in a)
  @functools.lru_cache(4096)
  def play(mask):
   pat=sum(np.isin(q-k,mask).astype(int)<<k for k in range(3))
   a=pred[pat,np.arange(n)];f=a>=64
   hits={s:f[ix].any(0).astype(int) for s,ix in elig.items()}
   def total(v):return sum(v,np.zeros(4,dtype='i8'))
   return dict(onsetMAE=-np.rint(abs(a[subset]-z[subset,None])*1e7).astype('i8').sum(0),H=total(hits.values()),both=total(hits[s] for s in paired),repeats=total(f[ix].sum(0) for ix in elig.values()),negMAE=-np.rint(abs(a-z[:,None])*1e7).astype('i8').sum(0),F=total(f[ix].any(0) for ix in neg.values()),**hits)
  b=play(())
  for i,name in enumerate(names):
   hh=[sum(int(p[0,j,i]>=64) for ix in elig.values() for j in ix if ls[j]==h) for h in [12,24]]
   services.append(dict(**meta,model=name,mae=-b['negMAE'][i]/1e7/n,H12=hh[0],H24=hh[1],duplicates=sum(hh)-b['H'][i],H=b['H'][i],matched=b['both'][i],F=b['F'][i],negative=len(neg)))
  for metric,source in [('H',elig),('both',paired),('repeats',elig),('negMAE',{j:[j] for j in range(n)}),('onsetMAE',{j:[j] for j in subset})]:
   units=[unit(s,a,'negMAE' if metric=='onsetMAE' else metric) for s,a in source.items()]
   p0=verify(t,units,play,metric,meta)
   annual.append(summary(t,p0,meta))
   for r in p0:r['den']=int(1e7*len(source)) if metric.endswith('MAE') else 1
   result+=p0
   if metric=='H':
    for s in storms:
     if s in elig:
      def omit(mask):return dict(H=play(mask)['H']-play(mask)[s])
      o=verify(t,[u for u in units if u.label!=s],omit,metric,meta,False)
     else:o=p0
     for r in o:loo.append(dict(storm=s,removed=int(s in elig),**{k:r[k] for k in ['period','a','b','intact','solo_low','solo_high','low','high','strict','min_ids','max_ids']}))
  print(y,coverage[-1],flush=True)
 for name,rows in [('ep_coverage',coverage),('ep_storms',audit),('ep_services',services),('ep_summary',annual),('ep_pairs',result),('ep_delete',loo),('ep_calendar',cal)]:write(name,rows)
if __name__=='__main__':run()
