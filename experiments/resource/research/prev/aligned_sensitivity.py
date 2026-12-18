from prep import *
from compare import clusters
from datetime import datetime
out=Path(sys.argv[1]);out.mkdir()
stats=[]; contrasts=[];counts=[];events=[];effects=[]
def ci(a):
 a=a[np.isfinite(a)]
 return (list(np.quantile(a,[.025,.975])) if len(a)>=1900 else ['',''])+[len(a)]
def groupkey(k,pan):return pan.split('/',1)[1] if '/' in pan else pan
def calc(k,pan,rows,P,issue,X):
 idx,tm,orb,y=map(np.array,zip(*[(i,t,g,float(v)) for i,t,g,v in rows if v!='']))
 I=issue[idx];years=np.array([s[:4] for s in I]);u=np.array([s[:10] for s in I])
 flux=np.array([solar(day) for day in u])
 med=np.full(len(I),np.nan)
 for yr in sorted(set(years)):
  g=years==yr
  v=np.array([solar(day) for day in sorted(set(u[g]))])
  if np.isfinite(v).any():med[g]=np.nanmedian(v)
 eligible=np.isfinite(flux)
 step=28 if k!='D3' else 0
 block=clusters(np.array([s[:10] for s in tm]),orb,step).reshape(-1)
 n=block.max()+1
 # Draw common target-time blocks by target year, or whole orbits.
 strata=np.zeros(n,int)
 if step:strata[block]=np.array([int(s[:4]) for s in tm])
 rng=np.random.default_rng(20261218)
 W=np.zeros((2000,n))
 for yr in np.unique(strata):
  j=np.where(strata==yr)[0];W[:,j]=rng.multinomial(len(j),[1/len(j)]*len(j),size=len(W))
 binary=k in ['D4','D5','KP'];rmse=k in ['D1','D2','D3']
 E={}
 for m,v in P.items():
  e=np.abs(v[:,idx]-y)
  E[m]=e if k=='D6' else e**2
 hh=X[idx,0] if k=='D6' else np.zeros(len(idx))
 extreme=(y<=-100) if k=='D2' else (y>=10) if k=='D1' else (y>=500) if k=='D3' else (abs(y-hh)>=20) if k=='D6' else (y==1)
 qual=np.isfinite(hh)
 direct=np.isfinite(X[idx,-(X.shape[1]//24)]) if rmse else qual
 base=dict(task='D7' if k=='KP' else k,panel=pan)
 allrows=np.ones(len(y),bool)
 roster=[('classic',m) for m in ['rule','ridge','boost','mlp','resnet','neural','bolt','chronos2','patch'] if m in E]
 if k in ['D2','D4','D5','KP','D6']:roster.extend([('ridge',m) for m in ['neural','chronos2','bolt'] if m in E])
 if k=='D6':roster.extend([('classic28','chronos228'),('classic28','bolt28')])
 def summary(mask):
  size=np.bincount(block[mask],minlength=n).astype(float)
  if not mask.any():return {}
  mass=size if step else (size>0).astype(float)
  den=W@mass
  ans={}
  for m,e in E.items():
   z=np.column_stack([np.bincount(block[mask],weights=v[mask],minlength=n) for v in e])
   if not step:z/=np.maximum(size,1)[:,None]
   point=z.sum(0)/mass.sum()
   boot=(W@z)/np.where(den>0,den,np.nan)[:,None]
   if rmse:point,boot=np.sqrt(point),np.sqrt(boot)
   ans[m]=(point.mean(),boot.mean(1))
  return ans
 def pair(tag,g,msk,local,store=True):
  scores=summary(msk);result={}
  if not scores:return result
  for ref,m in roster:
   v,b=scores[m];r,a=scores[ref]
   l,h,good=ci(b-a)
   if store:stats.append(dict(**base,year=tag,group=g,n=msk.sum(),blocks=len(set(block[msk])),direct=direct[msk].sum(),ref=ref,model=m,loss=v,reference=r,delta=v-r,lo=l,hi=h,valid=good))
   result[ref,m]=(v-r,b-a)
  return result
 def contrast(tag,name,valid,hi):
  lo=valid&~hi;high=valid&hi
  L=pair(tag,name+'-',lo,None);H=pair(tag,name+'+',high,None)
  if L and H:
   for m in H:
    a,b=H[m];c,d=L[m]
    l,h,good=ci(b-d)
    contrasts.append(dict(**base,year=tag,split=name,low_n=lo.sum(),high_n=high.sum(),low_blocks=len(set(block[lo])),high_blocks=len(set(block[high])),ref=m[0],model=m[1],low_delta=c,high_delta=a,difference=a-c,lo=l,hi=h,valid=good))
 for yr in ['pool']+sorted(set(years)):
  z=allrows if yr=='pool' else years==yr
  counts.append(dict(**base,year=yr,n=z.sum(),available=(eligible&z).sum(),high=(z&(flux>=150)).sum(),median=np.nanmedian(med[z]) if yr!='pool' and np.isfinite(med[z]).any() else '',extreme=(z&extreme).sum()))
  pair(yr,'all',z,None)
  contrast(yr,'flux150',eligible&z,flux>=150)
  contrast(yr,'annual',eligible&z,flux>=med)
  contrast(yr,'tail',qual&z,extreme)
  if k=='D2':contrast(yr,'severe',z,y<=-150)
  if k in ['D2','D6']:
   for label,mask in [('normal',~extreme),('tail',extreme)]:
    contrast(yr,label+'_flux',qual&eligible&z&mask,flux>=150)
 if k=='D2':
  for th in [-100,-150]:
   ii=np.where(y<=th)[0]
   times=np.array([np.datetime64(x[:19]) for x in tm])
   groups=np.split(ii,np.where(np.diff(times[ii])>np.timedelta64(24,'h'))[0]+1)
   for ref,m in roster:
    if ref!='classic':continue
    gap=E[m].mean(0)-E[ref].mean(0)
    total=gap[ii].sum();arr=[]
    for ix in groups:
     ix0=ix[np.argmin(y[ix])]
     r=dict(limit=th,model=m,start=tm[ix[0]],end=tm[ix[-1]],samples=len(ix),peak_time=tm[ix0],target=y[ix0],solar=flux[ix0],pred=P[m][:,idx[ix0]].mean(),classic=P[ref][:,idx[ix0]].mean(),mse_delta=gap[ix].mean(),removed_mse_delta=(total-gap[ix].sum())/(len(ii)-len(ix)))
     events.append(r);arr.append(r)
    d=np.array([x['mse_delta'] for x in arr])
    bs=np.random.default_rng(17).choice(d,size=(5000,len(d))).mean(1)
    effects.append(dict(limit=th,model=m,n=len(ii),episodes=len(groups),better=sum(d<0),tied=sum(d==0),mean_event_mse_delta=d.mean(),low=np.quantile(bs,.025),high=np.quantile(bs,.975),pooled_mse_delta=total/len(ii),min_omit=min(r['removed_mse_delta'] for r in arr),max_omit=max(r['removed_mse_delta'] for r in arr),tail_sse=total,all_sse=gap.sum()))
for k in ['D1','D2','D3','D4','D5','D6','KP']:
 data=json.loads(Path(k+'.json').read_text())
 P=dict(np.load(k+'.npz',allow_pickle=False));issue=P.pop('issue');X=P.pop('X')
 if k=='D6':
  for m in ('bolt','chronos2'):P[m]=np.load(home/f'aligned/{m}.npy')
 pool=defaultdict(list)
 for name,rows in data.items():
  if k=='D4' and not name.endswith('header/2/gfz'):continue
  if k=='D5' and not name.endswith('header/2/edited'):continue
  pool[groupkey(k,name)].extend(rows)
 assert pool
 for name,rows in pool.items():calc(k,name,rows,P,issue,X)
 print(k,len(stats),flush=True)
for n,a in [('stats',stats),('contrasts',contrasts),('counts',counts),('events',events),('effects',effects)]:save(out/(n+'.csv'),a)
