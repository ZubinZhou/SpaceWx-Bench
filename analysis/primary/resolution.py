"""Frozen paired comparisons and conditional detectable shifts at 80% power."""
from p0common import *
from primary import reduce_score
B=20000
def draws(task,panels,span,seed):
    rng=np.random.default_rng(seed)
    def panel_draws(block):
        loss=np.concatenate([a.loss for a in block])
        if task=='D3':
            u=block[0].orbits
            key=np.unique(u,return_inverse=True)[1]
            year=np.zeros(len(u),int)
        else:
            day=np.concatenate([a.dates.astype('U10') for a in block]).astype('datetime64[D]')
            y=day.astype('datetime64[Y]')
            year=y.astype(int)
            key=np.unique(year*400+(day-y.astype('datetime64[D]')).astype(int)//span,return_inverse=True)[1]
        n=key.max()+1
        group=np.zeros(n,int);group[key]=year
        size=np.bincount(key)
        summed=np.stack([np.bincount(key,weights=e) for e in loss.T],axis=-1)
        if task=='D3':summed/=size[:,None];size=np.ones(n)
        w=np.zeros((B,n))
        for yr in np.unique(group):
            g=np.flatnonzero(group==yr)
            w[:,g]=rng.multinomial(len(g),np.full(len(g),1/len(g)),size=B)
        y=(w@summed)/(w@size)[:,None]
        if task in ['D1','D2','D3']:y=np.sqrt(y)
        return n,y
    if task=='D3':
        d=[panel_draws([p]) for p in panels]
        return sum(a for a,b in d),np.mean([b for a,b in d],axis=0)
    if task=='D6':
        # The schedules verify identical target timestamps for each of the three leads.
        assert len({tuple(p.dates) for p in panels})==1
    return panel_draws(panels)
def mde(delta,draw):
    # Center empirical errors under zero. Translate this noise law in either direction.
    x=draw-draw.mean()
    lower,upper=np.quantile(x,[.025,.975])
    if not lower<0<upper:raise ValueError('Insufficient variation')
    def power(d):return ((x+d<lower)|(x+d>upper)).mean()
    def minimum(sign):
        # Earliest shift crossing 80% in the empirical two-sided rejection function.
        aa,bb=(lower,upper) if sign==1 else (-upper,-lower)
        z=np.sort(sign*x)
        candidates=np.nextafter(bb-z[::-1],np.inf)
        candidates=candidates[candidates>=0]
        rejected=np.searchsorted(z,aa-candidates,side='left')+len(z)-np.searchsorted(z,bb-candidates,side='right')
        k=np.where(rejected>=.8*len(z))[0][0]
        return candidates[k]
    pos,neg=minimum(1),minimum(-1)
    pv=min(1.,2*(1+min(np.sum(x<=delta),np.sum(x>=delta)))/(1+len(x)))
    return dict(advantage=delta,lo=delta-upper,hi=delta-lower,se=draw.std(ddof=1),mde80_gain=pos,mde80_loss=neg,
                size_self=power(0),power_gain=power(pos),power_loss=power(-neg),p_boot=pv)
def run():
    from load_primary import fetch
    main=[];support=[];precision=[];panels=[];contrast=[];checks=[]
    full=read(E/'resource/development.csv')
    for t,parts,scheduled in fetch():
        refs=[p.ref for p in parts]
        panels.extend(refs)
        labels=np.concatenate([p.y for p in parts])
        unique=set().union(*(x.alltargets for x in parts))
        dated=set().union(*(set(x.dates) for x in parts))
        if t=='D3':
            unique={(a.panel,d) for a in parts for d in a.alltargets};dated={(a.panel,d) for a in parts for d in a.dates}
        for p in parts:
            item,=[q for q in full if q['task']==t and q['panel']==p.panel]
            assert (int(item['scheduled']),int(item['verified']))==(p.scheduled,len(p.y))
            support.append(dict(task=t,panel=p.panel,scheduled=p.scheduled,verified=len(p.y),targets=len(p.alltargets),
              positives=int(p.y.sum()) if t in ('D4','D5','D7') else '',orbits=len(set(p.orbits)) if t=='D3' else '',
              start=min(p.dates),end=max(p.dates)))
        r=dict(task=t,unit=refs[0]['metric'],all_calls=scheduled,primary_calls=sum(p.scheduled for p in parts),
               verified=len(labels),distinct_targets=len(unique),verified_targets=len(dated),
               positive_targets=int(labels.sum()) if t in ['D4','D5','D7'] else '')
        for name in list(refs[0])[4:]:r[name]=reduce_score(refs,name)
        main.append(r)
        if t=='D6':print('D6 dates',len(dated))
        for span in ([0] if t=='D3' else [28,14,56]):
            n,arr=draws(t,parts,span,20261219+int(t[-1])*100+span)
            for j,model in enumerate(['LightGBM','CatBoost'],1):
                diff=r['ridge']-r[model]
                d=arr[:,0]-arr[:,j]
                x=mde(diff,d)
                a=dict(task=t,model=model,metric=r['unit'],days=span,clusters=n,**x,relative_mde=x['mde80_gain']/r['ridge'])
                precision.append(a)
                # Independent half of resamples for held-out internal calibration.
                h=mde(diff,d[:B//2])
                lo,hi=np.quantile(d[:B//2]-d[:B//2].mean(),[.025,.975])
                z=d[B//2:]-d[B//2:].mean()
                power=lambda p:np.mean((z+p<lo)|(z+p>hi))
                checks.append(dict(task=t,model=model,days=span,null=power(0),gain=power(h['mde80_gain']),loss=power(-h['mde80_loss'])))
                if span in (28,0) and j==1:
                    contrast.append(dict(a))
                    print('primary',t,n,*[round(float(x[k]),6) for k in ['advantage','lo','hi','mde80_gain','p_boot']],flush=True)
    assert sum(r['all_calls'] for r in main)==67028 and len(contrast)==7
    pmax=0
    for i,r in enumerate(sorted(contrast,key=lambda r:r['p_boot'])):
        pmax=max(pmax,min(1,(7-i)*r['p_boot']))
        r['p_holm']=pmax
    for name,records in [('panels',panels),('primary',main),('support',support),('resolution',contrast),('resolution_checks',precision),('calibration',checks)]:
        write(name,records)
if __name__=='__main__':run()
