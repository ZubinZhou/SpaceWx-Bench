"""Run at data custodian. Export only aggregate blocks and training receipts."""
from run import *
import csv,zipfile
records=[];losses=[];alerts=[];prev={};seeds=[]
def write(name,rows):
    with open(name+'.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
for y in yrs:
    P={};runs={}
    tr,Y,t=build(y)
    n=hours(y);u=np.arange(48,n-24,3);blocks=u//672
    active=bins(data,y,n,False)[:,0]<=-50
    recent=active[u[:,None]+np.arange(-25,-1)].any(1)
    group=np.where(active[u-2],2,recent.astype(int))
    assert np.array_equal(group==2,t[:,-1,0]<=-50) and np.array_equal(group>0,(t[:,-24:,0]<=-50).any(1))
    idx=np.flatnonzero(active[24:] & ~np.lib.stride_tricks.sliding_window_view(active,25)[:,:24].any(1))+24
    start=np.r_[idx,n*3]
    ahead=start[np.searchsorted(idx,u+6)]
    mask=u+30<=n
    outcomes=np.stack([start[np.searchsorted(idx,u)]<u+24,active[u[:,None]+np.arange(24)].any(1),ahead<u+30],1)
    # Alternate hour-by-hour labels, independent of searchsorted
    flags=np.array([i>=24 and active[i] and not any(active[i-24:i]) for i in range(n)])
    for j,series in enumerate([flags,active,flags]):
        d=6 if j==2 else 0
        assert all(outcomes[i,j]==any(series[v+d:v+d+24]) for i,v in enumerate(u) if j!=2 or mask[i])
    for arch in ('TCN','GRU','MLP','Tree'):
        same={}
        for v in ('SMLH' if arch!='Tree' else 'SH'):
            name=arch+v; ps=[]
            for seed in (SEEDS if arch!='Tree' else [0]):
                key=out/f'{y}_{arch}_{v}_{seed}'
                row=json.loads(key.with_suffix('.json').read_bytes())
                path=key.with_suffix('.npz');assert sha(path)==row['stamp']
                assert row['test_id']==array_id(t) and row['train_id']==array_id(tr) and row['y_id']==array_id(Y)
                assert all(sha(Path(f))==s for f,s in row['code'].items())
                if seed:
                    pair=(row['initial'],row['orders'])
                    assert pair==same.setdefault(seed,pair)
                with np.load(path,allow_pickle=False) as fp:
                    q=fp['p']; assert array_id(q)==row['pred']
                    assert all(np.isfinite(fp[k]).all() for k in fp)
                ps.append(q)
                records.append(dict(name=key.name,steps=row['steps'],n=row['n'],train=row['train'],runtime=row['runtime'],pred=row['pred'],sha=row['stamp'],init=row.get('initial',''),orders=hashlib.sha256(str(row.get('orders')).encode()).hexdigest(),device=row['bus']))
            P[name]=np.mean(ps,0);runs[name]=np.stack(ps)
    ok=mask & ~outcomes[:,2]
    fit=ok & (u+31<n-648)
    cuts={k:np.sort(p[fit,2])[::-1][fit.sum()//20] for k,p in P.items()}
    if y==2000:prev=cuts;continue
    for j,ev in enumerate(['entry','presence','ahead']):
        valid=mask if j==2 else np.ones(len(u),bool)
        for b in range(14):
            for g in range(3):
                use=valid & (blocks==b) & (group==g)
                scores={k:float(np.sum((p[use,j]-outcomes[use,j])**2)) for k,p in P.items()}
                losses.append(dict(year=y,event=ev,block=b,state=g,n=use.sum(),pos=outcomes[use,j].sum(),**scores))
        for k,a in runs.items():
            if k.startswith('Tree'):continue
            for s,q in zip(SEEDS,a):
                seeds.append(dict(year=y,model=k,event=ev,seed=s,n=valid.sum(),loss=float(np.sum((q[valid,j]-outcomes[valid,j])**2))))
    ids=np.unique(ahead[mask&outcomes[:,2]])
    for method in ('prior','equal'):
        hit={};alarm={}
        for k,p in P.items():
            if method=='prior':z=mask & (p[:,2]>prev[k])
            else:
                order=np.argsort(-p[:,2],kind='stable')
                z=np.zeros(len(u),bool)
                z[order]=np.cumsum(ok[order])<=ok.sum()//20
                z &=mask
                assert sum(z & ok)==sum(ok)//20
            alarm[k]=z&ok
            hit[k]=np.isin(ids,ahead[z & outcomes[:,2] & (ahead-u>=18)])
        for b in range(14):
            keep=(ids//672==b);use=(blocks==b)
            vals={}
            for k in P:
                vals[k]=int(hit[k][keep].sum())
                vals[k+'_fp']=int(alarm[k][use].sum())
                if k[-1] in 'SL' and k[:-1]+'H' in hit:
                    h=hit[k[:-1]+'H']
                    vals[k+'_added']=int(sum(keep & h & ~hit[k]))
                    vals[k+'_lost']=int(sum(keep & ~h & hit[k]))
            alerts.append(dict(year=y,method=method,block=b,events=keep.sum(),neg=sum(use&ok),**vals))
    prev=cuts
assert len(records)==190
for k,r in [('blocks',losses),('alerts',alerts),('seeds',seeds),('receipts',records)]:write(k,r)
with zipfile.ZipFile('blocks.zip','w',zipfile.ZIP_DEFLATED) as z:
    for k in ['blocks','alerts','seeds','receipts']:z.write(k+'.csv')
print(sha(Path('blocks.zip')),len(records))
