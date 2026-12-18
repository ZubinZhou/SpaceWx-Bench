from commoncheck import *
def rows(key):return loadrows(O/(key+'.csv'))
def group(rows,fields):
 out=defaultdict(list)
 for r in rows:out[tuple(r[f] for f in fields.split())].append(r)
 return out
def margins(r):return tuple(int(r[k]) for k in ('intact','solo_low','solo_high','low','high'))
def check():
 z=rows('kp_pairs');base=loadrows(Path('baseline.csv'))
 assert len(z)==1200 and len(base)==120
 ref={(r['period'],r['protocol'],r['metric'],r['a'],r['b']):margins(r) for r in base}
 n=0;d={}
 for r in z:
  pref=r['period'],r['policy'],r['rotation'],r['cut'],r['metric'],r['a'],r['b']
  d[pref]=r
  if r['rotation']=='-1' and r['policy']=='chain' and r['cut']!='joint_locked':
   assert margins(r)==ref[r['period'],'original' if r['cut']=='per' else 'joint5',r['metric'],r['a'],r['b']]
   n+=1
 assert n==120
 x=rows('kp_cross');assert len(x)==5760
 for r in x:
  ref=d[r['period'],r['test_policy'],r['rotation'],r['cut'],r['metric'],r['a'],r['b']]
  assert int(ref['low'])<=int(r['margin'])<=int(ref['high'])
  if r['test_policy']==r['policy'] and r['rotation']==r['source']:assert int(r['margin'])==int(ref['low' if r['side']=='min_ids' else 'high'])
 print('P0 interval matches',n,'cross-policy replays',len(x))
 ref=loadrows(ex/'reliability/tables/cross3/pairs.csv')
 ref={(r['year'],r['pair']):r for r in ref if r['task']=='EP' and r['pct']=='5' and r['mode']=='two'}
 assert len(ref)==30
 for r in rows('ep_pairs'):
  if r['metric']!='negMAE':continue
  a,b=r['a'],r['b'];s=1 if (r['period'],a+'>'+b) in ref else -1
  v=ref[r['period'],a+'>'+b if s==1 else b+'>'+a]
  for u,k in [('intact','intact'),('low','low' if s==1 else 'high'),('high','high' if s==1 else 'low'),('separate','solo_low' if s==1 else 'solo_high')]:
   assert abs(float(v[u])-s*int(r[k])/int(r['den']))<1.01e-7
 print('EP original MAE pairs',len(ref))
 assert len(rows('ep_delete'))==558 and len(rows('hist_delete'))==480
 total=[]
 for (metric,a,b),g in group(rows('ep_pairs'),'metric a b').items():
  assert len(g)==5
  val=np.sum([margins(r) for r in g],axis=0)
  den=sum(int(r['den']) for r in g) if metric.endswith('MAE') else 1
  total.append(dict(metric=metric,a=a,b=b,den=den,intact=val[0],solo_low=val[1],solo_high=val[2],low=val[3],high=val[4],strict=flag(int(val[3]),int(val[4]))))
 write('ep_pool',total)
 shifts=[]
 for (policy,cut,metric),g in group(z,'policy cut metric').items():
  base={(r['period'],r['a'],r['b']):r for r in g if r['rotation']=='-1'}
  for (rot,),new in group(g,'rotation').items():
   cnt=defaultdict(int)
   for r in new:
    old=base[r['period'],r['a'],r['b']]
    a,b=int(old['strict']),int(r['strict'])
    cnt['same' if a==b!=0 else 'reverse' if a*b<0 else 'lost' if a else 'added' if b else 'neither']+=1
    cnt['different']+=int(margins(r)[3:]!=margins(old)[3:])
   shifts.append(dict(policy=policy,cut=cut,metric=metric,rotation=rot,old=sum(abs(int(r['strict'])) for r in base.values()),new=sum(abs(int(r['strict'])) for r in new),**{k:cnt[k] for k in ['same','reverse','lost','added','neither','different']}))
 write('kp_changes',shifts)
 a=rows('hist_alarm');summary=[]
 for (panel,rule,window,subset),g in group(a,'panel rule window subset').items():
  rates=[float(r['fp_pct']) for r in g if r['fp_pct']]
  if not rates:continue
  assert len(rates)==6
  summary.append(dict(panel=panel,rule=rule,window=window,subset=subset,negative=g[0]['negative'],minimum=min(rates),median=np.median(rates),maximum=max(rates)))
 write('hist_rates',summary)
 o=[]
 for (panel,month),g in group(rows('hist_delete'),'panel month').items():
  orig=[r for r in rows('hist_pairs') if r['panel']==panel and r['rule']=='joint' and r['metric']=='H']
  def rel(records):return {(r['a'],r['b'],r['strict']) for r in records if r['strict']!='0'}
  a,b=rel(orig),rel(g)
  o.append(dict(panel=panel,month=month,removed=g[0]['removed'],original=len(a),after=len(b),retained=len(a&b),lost=len(a-b),added=len(b-a)))
 write('hist_robust',o)
def companion():
 raw=flare.source()['panels'];d5=[];d6=[]
 q=flare.thresholds(raw['val'],4,5)
 for k in ['val','2025','2026']:
  days=raw[k];scores=np.array([flare.options(day,set(),4) for day in days.values() if day['y']==0])
  cnt=sum(len(d['rows']) for d in days.values())
  missing=sum(not l for d in days.values() for _,_,l,_ in d['rows'])
  for j,name in enumerate(flare.NAMES):
   a=(scores[:,:,j]>q[j]).any(1)
   d5.append(dict(panel=k,model=name,days=len(days),calls=cnt,covered=cnt-missing,known=sum(d['y']!=None for d in days.values()),positive=sum(d['y']==1 for d in days.values()),negative=len(a),threshold=q[j],alerts=a.sum(),pct=100*a.mean()))
 pan=tasks.Panel('D6',tasks.issue('D6'))
 for y in ['2024','2025','2026']:
  # Group by first target year, keeping all three leads of an issue together.
  dates={r[0] for r in pan.rows if r[2]==21 and r[1][:4]==y}
  part=[r for r in pan.rows if r[0] in dates];assert len(part)==len(dates)*3
  for n in tasks.RADIO:
   err=[abs(r[5][n][0]-pan.obs[r[1]]) for r in part]
   d6.append(dict(first_target_year=y,model=n,issues=len(dates),first=min(dates),last=max(dates),mean_F107=np.mean([pan.obs[r[1]] for r in part if r[2]==21]),mae=np.mean(err)))
 assert sum(d['issues'] for d in d6)==4*981
 write('d5_windows',d5);write('d6_windows',d6)
if __name__=='__main__':
 check();companion()
 for p in sorted(O.glob('*.csv')):print(p.stem,len(loadrows(p)))
