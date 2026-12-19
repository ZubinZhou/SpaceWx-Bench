"""Past-only rolling D2 models, with solar activity from the original hourly files."""
from p0common import *
FS=Path(os.environ['FS'])
def run():
    x=np.load(FS/'private/hourly.npy',mmap_mode='r')
    base=np.datetime64('1974-01-01T00','h')
    a=np.load(FS/'private/pred2_all.npz')
    b=np.load(FS/'private/pred2_clean.npz')
    u=a['u'].astype('datetime64[h]')
    assert len(u)==73048 and np.all(np.diff(u).astype(int)==3)
    yr=u.astype('datetime64[Y]').astype(int)+1970
    ids=(u-base).astype(int)
    y=x[ids+24,0];valid=a['complete']
    np.testing.assert_equal(valid,b['complete']);np.testing.assert_equal(a['u'],b['u'])
    idx=ids[:,None]-np.arange(25,1,-1)
    np.testing.assert_equal(valid,np.isfinite(x[idx,:5]).all((1,2)))
    years=np.arange(1985,2010)
    assert np.isfinite(y).all()
    sun={}
    for r in read(FS/'d2_raw.csv'):
        year=int(r['year'])
        if not 1985<=year<=2010:continue
        f=FS/'raw'/f'omni2_{year}.dat'
        assert sha(f)==r['digest']
        # NASA SPDF OMNI hourly format, columns 40 (daily sunspot no. v2), 41 (Dst).
        v,d=np.loadtxt(f,usecols=(39,40),unpack=True)
        off=int((np.datetime64(f'{year}-01-01T00','h')-base).astype(int))
        np.testing.assert_equal(x[off:off+len(d),0],d)
        ss=v.reshape(-1,24)
        assert np.all(ss==ss[:,0,None]) and not (v==999).any()
        if year<=2009:sun[year]=ss[:,0].mean()
    bins=np.quantile(list(sun.values()),[1/3,2/3])
    level={k:['low','middle','high'][np.searchsorted(bins,v,side='left')] for k,v in sun.items()}
    activity=np.array([level[y] for y in years])
    # All four cases share the same observed targets.
    pred=[];names=[];audit=[]
    for policy,model in [('all',a),('clean',b)]:
        for r in read(FS/f'd2_folds_{policy}.csv'):
            if r['features']!='full':continue
            assert r['first_train']<r['last_train_target']<r['val_start']<r['last_val_target']<r['test_start']
            ii=(yr>=int(r['start']))&(yr<int(r['start'])+5)
            assert ii.sum()==int(r['scheduled']) and valid[ii].sum()==int(r['complete'])
        for refit in ['periodic','fixed']:
            pred.append(model[refit][:,2:]);names.append((policy,refit))
        audit.append(dict(file='pred2_'+policy+'.npz',sha256=sha(FS/('private/pred2_'+policy+'.npz'))))
    P=np.stack(pred,axis=1)
    assert P.shape==(len(y),4,2) and np.isfinite(P).all()
    sq=(P-y[:,None,None])**2
    annual=[];output=[];activity_rows=[];matched=[]
    cnt=[];sums=[]
    for year in years:
        z=yr==year; mask=[z,z&valid]
        ss=[sq[m].sum(0) for m in mask]; nn=[int(m.sum()) for m in mask]
        cnt.append(nn);sums.append(ss)
        metrics=np.sqrt(np.array(ss)/np.array(nn)[:,None,None])
        info=dict(year=year,activity=level[year],ssn=sun[year],calls=z.sum(),kept=mask[1].sum(),
                  severe=(y[z]<=-100).sum(),kept_severe=(y[mask[1]]<=-100).sum())
        activity_rows.append(info)
        for j,(policy,refit) in enumerate(names):
            r=metrics[:,j,:];g=r[:,0]-r[:,1]
            annual.append(dict(**info,training=policy,refit=refit,ridge=r[0,0],tree=r[0,1],gap=g[0],retained_gap=g[1],shift=g[0]-g[1]))
    n=np.array(cnt);s=np.array(sums)
    rng=np.random.default_rng(20261219)
    groups=[('all',years>0)]+[(k,activity==k) for k in ['low','middle','high']]+[(str(y0)+'-'+str(y0+4),(years>=y0)&(years<y0+5)) for y0 in range(1985,2010,5)]
    for scope,keep in groups:
        v=np.flatnonzero(keep)
        # Year-paired bootstrap preserves all events and keeps the fitted predictions fixed.
        w=np.vstack([np.ones(len(v)),rng.multinomial(len(v),np.full(len(v),1/len(v)),10000)])
        N=w@n[v];S=np.einsum('bi,ijkl->bjkl',w,s[v])
        R=np.sqrt(S/N[:,:,None,None]);G=R[:,:,:,0]-R[:,:,:,1];shift=G[:,0]-G[:,1]
        level_years=years[v]
        for j,(policy,refit) in enumerate(names):
            rec=dict(scope=scope,training=policy,refit=refit,years=len(v),calls=int(N[0,0]),kept=int(N[0,1]),
                     severe=sum(r['severe'] for r in activity_rows if r['year'] in level_years),
                     severe_kept=sum(r['kept_severe'] for r in activity_rows if r['year'] in level_years),
                     ridge=R[0,0,j,0],tree=R[0,0,j,1],kept_ridge=R[0,1,j,0],kept_tree=R[0,1,j,1])
            for k,z in [('gap',G[:,0,j]),('retained_gap',G[:,1,j]),('shift',shift[:,j])]:
                rec[k]=z[0];rec[k+'_lo'],rec[k+'_hi']=np.quantile(z[1:],[.025,.975])
            output.append(rec)
            if j==0:print(scope,int(N[0,1]),*[round(rec[k],3) for k in ['gap','retained_gap','shift','shift_lo','shift_hi']])
        for k,p in [('gain_all',G[:,0,0]-G[:,0,2]),('gain_kept',G[:,1,0]-G[:,1,2]),('shift',shift[:,0]-shift[:,2]),
                    ('ridge_benefit',R[:,0,2,0]-R[:,0,0,0]),('tree_benefit',R[:,0,2,1]-R[:,0,0,1])]:
            lo,hi=np.quantile(p[1:],[.025,.975])
            matched.append(dict(scope=scope,metric=k,estimate=p[0],lo=lo,hi=hi))
    write('solar_years',annual);write('solar_history',output);write('solar_training',matched);write('solar_files',audit)
if __name__=='__main__':run()

