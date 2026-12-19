"""Re-score frozen D2 packs. No training, forecasting or provider downloads."""
from pathlib import Path
import argparse, io, hashlib, json, sys
import numpy as np
from native_control import rows, save

def data(repo,root):
    grid=rows(root/'local/D2/dst-grid/inputs/grid.csv')
    issue=np.array([r['issue_utc'][:13] for r in grid],'datetime64[h]')
    truth=np.array([float(r['truth_nt']) for r in grid])
    xx=[]; pp=[]
    for year in (2023,2024,2025):
        with np.load(root/f'local/D2/folds/dst-grid/{year}.npz') as f:
            np.testing.assert_equal(f['test_time'].astype('datetime64[ns]').astype('datetime64[h]'),issue[issue.astype('datetime64[Y]').astype(str)==str(year)])
            xx.append(f['test_x'])
        pp.append(np.load(root/f'results/local/D2_{year}_score.npz')['test'])
    x,p=np.concatenate(xx),np.concatenate(pp)
    source=repo/'experiments/comparisons/external'
    sys.path.insert(0,str(source))
    vendor=root/'external-results/vendor/test.csv'
    assert hashlib.sha256(vendor.read_bytes()).hexdigest()==json.loads((source/'sources.json').read_text())['test.csv']['sha256']
    wind=np.array([r['timestamp'] for r in rows(vendor)],'datetime64[h]')
    assert np.all(wind[1:]>wind[:-1])
    history=issue[:,None]-np.arange(25,1,-1)
    use=(history[:,0]>=wind.min())&(history[:,-1]<=wind.max())
    native=np.isfinite(x[use]).all((1,2))
    keep=np.isin(history[use],wind).all(1)
    t,y=issue[use],truth[use]
    assert (len(issue),use.sum(),native.sum(),keep.sum())==(8760,5841,5328,4353) and native[keep].all()
    assert np.unique(t.astype('datetime64[Y]').astype(str),return_counts=True)[1].tolist()==[2920,2921]
    idx=(history-history.min()).astype(int)
    dst=np.full(idx.max()+1,np.nan)
    dst[idx]=x[:,:,0]
    np.testing.assert_equal(dst[idx],x[:,:,0])
    target=(t+24-history.min()).astype(int)
    np.testing.assert_allclose(dst[target],y)
    crossings=np.flatnonzero(dst<=-50)
    storm=np.zeros(len(t),int)
    for span in np.split(crossings,np.flatnonzero(np.diff(crossings)>24)+1):
        inside=(target>=span[0])&(target<=span[-1])
        if inside.any() and dst[span].min()<=-100:
            storm[inside]=storm.max()+1
    assert (storm.max(),(storm>0).sum(),(y<=-100).sum(),(y[keep]<=-100).sum())==(17,275,65,28)
    return issue,truth,p,use,native,keep,storm

def score(repo,root,out,manifest,read):
    if not __debug__: raise ValueError('Retain checks by running without -O')
    out.mkdir(exist_ok=True,parents=True)
    issue,truth,p,use,native,keep,storm=data(repo,root)
    from solar import paired
    t=issue[use]
    refs=repo/'experiments/findings'
    ref,=[r for r in rows(refs/'matrix.csv') if r['task']=='D2']
    ann=[r for r in rows(refs/'annual.csv') if r['task']=='D2']
    packs=json.loads(manifest.read_text())
    for r in rows(refs/'reloaded.csv'):
        if r['key'].startswith('D2_'):
            assert packs[f"runs/{r['key']}_{r['model']}_{r['seed']}.npz"]==r['sha']
    def load(k):
        raw=read(k)
        if hashlib.sha256(raw).hexdigest()!=packs[k]: raise ValueError('Wrong frozen pack '+k)
        return np.load(io.BytesIO(raw),allow_pickle=False)
    pred=dict(history=p[:,[0]],ridge=p[:,[2]],LightGBM=p[:,[3]])
    d=load('D2deep.npz')
    np.testing.assert_allclose(d['classic'].ravel(),p[:,2],rtol=0,atol=1e-8)
    pred['channel_attention']=d['channel'].T
    for name in ('CatBoost','MagNetAdapt','LSTM','iTransformer','DLinear','PatchTST','TimesFM'):
        parts=[]
        for yr in [2023,2024,2025]:
            suffixes=['_17.npz','_43.npz'] if name in ['DLinear','PatchTST','iTransformer','LSTM'] else ['.npy' if name=='TimesFM' else '.npz']
            arrays=[]
            for suff in suffixes:
                z=load(f'runs/D2_{yr}_{name}{suff}')
                a=z if suff=='.npy' else z['pred']
                assert a.size==sum(issue.astype('datetime64[Y]').astype(str)==str(yr))
                arrays.append(a.ravel())
            parts.append(np.column_stack(arrays))
        pred[name]=np.vstack(parts)
    def rms(e): return np.sqrt(np.mean(e**2,axis=0))
    checks=[]
    for name,a in pred.items():
        e=a.astype(float)-truth[:,None]
        values=rms(e)
        print(name,values.mean(),float(ref[name]),flush=True)
        np.testing.assert_allclose(values.mean(),float(ref[name]),rtol=0,atol=1.e-6)
        checks.append(dict(model=name,n=len(truth),observed=values.mean(),published=ref[name],replicates=len(values)))
        annual=[r for r in ann if r['model']==name]
        if name=='channel_attention':
            r,=[r for r in rows(repo/'experiments/resource/tests/deep.csv') if (r['task'],r['model'],r['span_days'])==('D2','channel','28')]
            np.testing.assert_allclose(values,[float(v) for v in r['seed_losses'].split('|')],atol=1e-7,rtol=0)
        else:
            assert len(annual)==3
            for r in annual:
                m=issue.astype('datetime64[Y]').astype(str)==r['year']
                np.testing.assert_allclose(rms(e[m]).mean(),float(r['loss']),rtol=0,atol=1e-6)
    errors=np.column_stack(list(pred.values()))[use]-truth[use,None]
    assert np.isfinite(errors).all()
    ix={}; n=0
    for name,a in pred.items():
        ix[name]=np.arange(n,n+a.shape[1]); n+=a.shape[1]
    metrics=[]; seeds=[]; leaves=[]
    group=[('all',np.ones(len(t),bool)),('native_complete',native),('no_strong_episode',storm==0),
           ('2023',t.astype('datetime64[Y]').astype(str)=='2023'),('2024',t.astype('datetime64[Y]').astype(str)=='2024')]
    univariate=['PatchTST','DLinear','TimesFM']
    for tag,m in group+[(f'omit_{k}',storm!=k) for k in range(1,18)]:
        omitted=tag.startswith('omit')
        full=rms(errors[m]); kept=rms(errors[m&keep])
        if not omitted: x,z=paired(t[m],errors[m],keep[m])
        for name,cols in ix.items():
            if name in ('history','ridge'): continue
            for key in (['history','ridge'] if name in univariate else ['ridge']):
                base=ix[key][0]
                g=full[base]-full[cols]; h=kept[base]-kept[cols]
                row=dict(scope=tag,model=name,ref=key,n=m.sum(),kept=(m&keep).sum(),rmse_full=full[cols].mean(),
                       rmse_kept=kept[cols].mean(),gap=g.mean(),retained_gap=h.mean(),shift=(g-h).mean())
                if omitted:
                    leaves.append(row);continue
                ga=x[:,base]-x[:,cols].mean(1); gb=z[:,base]-z[:,cols].mean(1)
                for label,v in [('gap',ga),('retained_gap',gb),('shift',ga-gb)]:
                    row[label+'_lo'],row[label+'_hi']=np.quantile(v,[.025,.975])
                metrics.append(row)
                for seed,u,v in zip(([17,43,101] if len(cols)==3 else [17,43] if len(cols)==2 else ['single']),g,h):
                    seeds.append(dict(scope=tag,model=name,ref=key,replicate=seed,gap=u,retained_gap=v,shift=u-v))
    ctrl=repo/'experiments/forecast-audit/controls'
    for r in rows(ctrl/'selection_d2_ci.csv'):
        if r['scope'] in ['all','native_complete','no_strong_episode']:
            s,=[v for v in metrics if v['scope']==r['scope'] and v['model']=='LightGBM']
            np.testing.assert_allclose([s[k] for k in ('shift','shift_lo','shift_hi')],
                     [float(r[k]) for k in ('shift','lo','hi')],atol=1e-8,rtol=0)
    for k,v in [('verification',checks),('scores',metrics),('replicates',seeds),('omit',leaves)]:
        save(out/('d2_'+k+'.csv'),v)
    print('Matched all frozen results and the three original LightGBM shifts and confidence intervals.')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','root','out','packs'): a.add_argument('--'+k,type=Path,required=True)
    opt=a.parse_args()
    score(opt.repo.resolve(),opt.root.resolve(),opt.out,Path(__file__).with_name('d2_hashes.json'),lambda k:(opt.packs/k).read_bytes())


