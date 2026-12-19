from pathlib import Path
import csv,sys,numpy as np
HERE=Path(__file__).resolve().parent
U=Path.cwd()/'external-results'
U.mkdir(exist_ok=True)
sys.path.insert(0,str(HERE.parent/'code'))
def rd(f):
 with f.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
def save(name,rows):
 with (U/(name+'.csv')).open('w',newline='',encoding='utf8') as h:
  w=csv.DictWriter(h,fieldnames=rows[0].keys(),lineterminator='\n');w.writeheader();w.writerows(rows)
def grid(split):
 a=rd(U/'vendor'/(split+'.csv'))
 t=np.array([r['timestamp'] for r in a],'datetime64[h]')
 assert np.all(t[1:]>t[:-1]) and all(r['timestamp'].endswith(':00:00') for r in a)
 ix=(t-t[0]).astype(int)
 x=np.full((ix[-1]+1,3),np.nan)
 x[ix]=np.array([[float(r[k]) for k in ['V','N','BZ_GSM']] for r in a])
 assert np.isfinite(x[ix]).all() and np.all(x[ix,0]>0)
 return t,ix,x
def inputs(split):
 t,ix,x=grid(split)
 idx=ix[ix>=49]
 X=x[idx[:,None]-np.arange(49,25,-1),0]
 return X,x[idx,0],t[0]+idx
def rms(a):return np.sqrt(np.mean(a*a,0))
def paired(d,e,mask):
 year=d.astype('datetime64[Y]');b=year.astype(int)*400+(d.astype('datetime64[D]')-year.astype('datetime64[D]')).astype(int)//28
 k,g=np.unique(b,return_inverse=True)
 rng=np.random.default_rng(20261219)
 w=np.zeros((2000,len(k)))
 for y in np.unique(k//400):
  i=np.flatnonzero(k//400==y)
  w[:,i]=rng.multinomial(len(i),np.ones(len(i))/len(i),len(w))
 def score(m):
  n=w@np.bincount(g,weights=m)
  return np.sqrt((w@np.stack([np.bincount(g,weights=a*a*m) for a in e.T],1))/n[:,None])
 return score(np.ones(len(d))),score(mask)
def interval(x):return np.round(np.quantile(x,[.025,.975]),5)
def native():
 x,y,_=inputs('train');X,Y,t=inputs('test')
 mu=np.nanmean(x,0);sd=np.nanstd(x,0)
 def enc(x):return np.c_[np.nan_to_num((x-mu)/sd),~np.isfinite(x)]
 a=enc(x);c=a.mean(0);a-=c
 beta=np.linalg.solve(a.T@a+.001*len(x)*np.eye(a.shape[1]),a.T@(y-y.mean()))
 valid=np.isfinite(X);complete=valid.all(1);anyv=valid.any(1)
 last=X[np.arange(len(Y)),23-valid[:,::-1].argmax(1)]
 pred=np.c_[np.where(anyv,last,y.mean()),y.mean()+(enc(X)-c)@beta]
 err=pred-Y[:,None];ts=grid('test')[0];dt=(ts[26:]-ts[:-26]).astype(int)
 out=[]
 for yr in ['all',*map(str,range(2020,2025))]:
  m=(t.astype('datetime64[Y]').astype(str)==yr) if yr!='all' else np.ones(len(t),bool)
  a,b=paired(t[m],err[m],complete[m]);di=interval((a[:,0]-a[:,1])-(b[:,0]-b[:,1]))
  for label,z in [('all',m),('partial',m&~complete),('any',m&anyv),('complete',m&complete)]:
   p,r=rms(err[z]);out.append(dict(year=yr,scope=label,n=z.sum(),no_history=(z&~anyv).sum(),persistence=p,ridge=r,gain=p-r,full_minus_complete_gain_low=di[0],high=di[1]))
 save('speed',out)
 save('clock',[dict(train_calls=len(y),test_rows=len(ts),test_calls=len(Y),row_pairs=len(dt),wrong_lag=(dt!=26).sum(),max_lag=dt.max())])
def dst():
 from factorial import get,F,B,local
 a=rd(F/'local/D2/dst-grid/inputs/grid.csv')
 issue=np.array([r['issue_utc'] for r in a]);tar=np.array([r['target_utc'] for r in a]);y=np.array([float(r['truth_nt']) for r in a])
 xx=[];pp=[];pos=0
 for s in get('D2')[1]:
  n=len(s.test.issue);sl=slice(pos,pos+n);pos+=n
  assert np.array_equal(s.test.issue,issue[sl]) and np.array_equal(s.test.target,tar[sl])
  xx.append(s.test.x.reshape(n,24,5));pp.append(np.load(local/('D2_'+s.fold+'_score.npz'))['test'])
 x=np.concatenate(xx);err=np.concatenate(pp)-y[:,None]
 ref=[q for q in rd(HERE.parent/'matrix.csv') if q['task']=='D2'][0]
 names=['ridge_min','tree_min','ridge_full','tree_full']
 np.testing.assert_allclose(rms(err),[float(ref[k]) for k in names],rtol=1e-10)
 t,ix,v=grid('test');u=issue.astype('U13').astype('datetime64[h]');target=tar.astype('U13').astype('datetime64[h]')
 assert np.all(target-u==np.timedelta64(24,'h'))
 i=(u-t[0]).astype(int)[:,None]-np.arange(25,1,-1)
 m=(i[:,0]>=0)&(i[:,-1]<=ix[-1])&(issue.astype('U4')<'2025')
 i=i[m];u=u[m];target=target[m];x=x[m];y=y[m];err=err[m];ext=v[i]
 ok=np.isfinite(ext);full=ok.all((1,2));own=np.isfinite(x).all((1,2));severe=y<=-100
 # Each UTC hour counted once when comparing actual common field values.
 _,ind=np.unique(i,return_index=True);audit=[]
 for j,k in enumerate(['V','N','BZ_GSM']):
  l=ext[:,:,j].ravel()[ind];r=x[:,:,j+1].ravel()[ind];both=np.isfinite(l+r)
  diff=abs(l[both]-r[both])
  audit.append(dict(field=k,hours=len(ind),external=np.isfinite(l).sum(),d2=np.isfinite(r).sum(),both=both.sum(),equal=(diff<1e-6).sum(),mae=diff.mean(),corr=np.corrcoef(l[both],r[both])[0,1]))
 save('fields',audit)
 out=[];ci=[]
 for yr in ['both','2023','2024']:
  g=(u.astype('datetime64[Y]').astype(str)==yr) if yr!='both' else np.ones(len(u),bool)
  for key,z in [('all',g),('time_only',np.isin(i,ix).all(1)),('latest',ok[:,-1].all(1)),('speed',ok[:,:,0].all(1)),('external',full),('excluded',~full),('own',own),('both_complete',own&full),('any_external',ok.all(2).any(1)),('nonstorm',~severe),('external_nonstorm',full&~severe)]:
   q=g&z;v=rms(err[q]);dates=target[q&severe].astype('datetime64[D]')
   out.append(dict(year=yr,scope=key,calls=q.sum(),storm=(q&severe).sum(),storm_dates=len(np.unique(dates)),**dict(zip(names,v)),info_ridge=v[0]-v[2],info_tree=v[1]-v[3],model_full=v[2]-v[3]))
  for base,sub in [('all',g),('native_complete',g&own)]:
   aa,bb=paired(u[sub],err[sub],full[sub])
   for label,k in [('ridge_min',0),('tree_min',1),('ridge_full',2),('tree_full',3),('info_ridge',(0,2)),('info_tree',(1,3)),('model_full',(2,3))]:
    def val(v):return v[...,k] if type(k)==int else v[...,k[0]]-v[...,k[1]]
    lo,hi=interval(val(aa)-val(bb))
    ci.append(dict(year=yr,base=base,metric=label,all_minus_external=val(rms(err[sub]))-val(rms(err[sub&full])),low=lo,high=hi))
 save('dst',out);save('uncertainty',ci)
if __name__=='__main__':
 native()
 if '--speed-only' not in sys.argv:dst()
