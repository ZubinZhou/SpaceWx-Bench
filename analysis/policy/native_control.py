"""R1 path-only and same-budget always-Native controls. Run with normal Python."""
from pathlib import Path
from dataclasses import replace
import argparse, sys, csv, os
import numpy as np

def rows(path):
    with path.open(encoding='utf-8-sig') as h:
        return list(csv.DictReader(h))

def save(path, records):
    with path.open('w', newline='', encoding='utf-8') as h:
        writer = csv.DictWriter(h, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)

def run(repo, base, out):
    if not __debug__:
        raise ValueError('Run without -O to retain checks')
    out.mkdir(parents=True, exist_ok=True)
    src = repo/'experiments/forecast-audit'
    sys.path.insert(0,str(src))
    os.chdir(base)
    import warning as w
    t=w.t
    ds=w.getds([t.entrant.issue(base/(key+'.csv'))[0] for key in ('latest','native','both')])
    def subset(a):
        return replace(a,x=a.x[:,[0,2]],columns=('native','lead'))
    train,val=map(subset,(w.s.train,w.s.val))
    def fit(alpha):
        model=w.ridge(train,alpha,True)
        return val.weight@((val.y-model(val))**2),alpha,model
    loss,alpha,model=min(fit(a) for a in (.001,.1,1.))
    np.testing.assert_allclose([loss,alpha],[.03521904233218519,.001],atol=1e-10,rtol=0)
    full=w.s.test
    d7=dict(zip(zip(full.issue,full.target),model(subset(full))))
    assert len(d7)==9664
    for d,tag in zip(ds,t.entrant.PANELS):
        v=t.entrant.view('fixed',tag.split('-')[1])
        np.testing.assert_array_equal(v.ids,d.ids)
        z=model(replace(w.s.test,x=np.column_stack([v.native,d.lead]),columns=('native','lead')))
        assert np.isfinite(z).all()
        if tag!='fixed-valid24':
            independent=np.array([d7.pop(k) for k in zip(d.issue,d.target)])
            np.testing.assert_allclose(independent,z,atol=1e-12,rtol=0)
        for j in range(4):
            ix=d.ids[:,j]>=0
            np.testing.assert_allclose(z[ix],d.p[ix,j,-3],atol=1e-12,rtol=0)
        t.append(d,'always',np.repeat(z[:,None],5,axis=1))
    assert len(d7)==16
    names=['Bulletin','Native','Combined','Always_fixed','Always_cal']
    q=t.joint_cut(ds[0],5)
    cols=[-5,-4,-3,-1,-1]
    cuts=q[:,[-5,-4,-3,-4,-1]]
    ref=rows(src/'controls/selection_r1_scores.csv')
    anchors=rows(base/'results/r1_events.csv')
    def pick(d,mask):
        ok=(d.ids>=0)&~np.isin(d.ids,mask)
        rank=np.where(ok.any(1),ok.argmax(1),4)
        p=d.p[np.arange(2*d.t),rank][:,cols]
        alert=p.reshape(2,d.t,-1)>cuts[:,None,:]
        covered=rank<4
        np.testing.assert_allclose(p[covered,1],p[covered,3],atol=1e-12,rtol=0)
        np.testing.assert_array_equal(alert[:,:,1].ravel()[covered],alert[:,:,3].ravel()[covered])
        return rank,p,alert
    d=ds[0]
    rank,p,a=pick(d,[])
    neg=d.y[:d.t]==0
    used=a[:,neg].any(0).sum(0)
    cap=int(.05*neg.sum())
    assert (used[[0,1,2,4]]<=cap).all()
    save(out/'r1_calibration.csv',[dict(model=n,q24=cuts[0,j],q48=cuts[1,j],negative=neg.sum(),
         allowed=cap,alerts=used[j],within_budget=used[j]<=cap,unavailable=(rank==4).sum()) for j,n in enumerate(names)])
    scores=[]; changes=[]; audit=[]; membership=[]
    for year,d in zip(['2025','2026'],ds[1:]):
        ev=t.Events(t.Study(d,q),0,False)
        Y=d.y[:d.t]
        day,di=np.unique(d.target[:d.t].astype('U10'),return_inverse=True)
        weights=w.weights(len(day))
        def day_sum(a):
            r=np.zeros((len(day),len(names)))
            np.add.at(r,di,a)
            return weights@r
        for case,mask in [('available',[]),('slot_gap',w.sv.gap('KP',year,d.files))]:
            rank,p,alert=pick(d,mask)
            absent=rank==4
            if case=='available':
                assert absent.sum()=={'2025':350,'2026':280}[year]
                original=p[:,3].copy()
            np.testing.assert_array_equal(original,p[:,3])
            available=~absent.reshape(2,d.t)
            early=np.zeros((d.t,len(names)),int)
            common=np.zeros_like(early)
            check={r['onset']:r for r in anchors if r['scenario']==case and r['year']==year}
            assert len(check)==len(ev.groups)
            for group in ev.groups:
                i=group[0]
                for k in group:
                    for j,l in enumerate([24,48]):
                        notice=l-3*(k-i)
                        if notice>=12:
                            early[i]=np.maximum(early[i],alert[j,k]*notice)
                            if available[j,k]:
                                common[i]=np.maximum(common[i],alert[j,k]*notice)
                r=check[d.target[i]]
                np.testing.assert_array_equal(early[i,:3],[int(r[a]) for a in ['latest','native','both']])
            hit=(early>0).astype(int)
            false=3*alert.any(0)*(Y==0)[:,None]
            sharedfalse=3*(alert&available[:,:,None]).any(0)*(Y==0)[:,None]
            err=(p-d.y[:,None])**2
            meanerr=err.reshape(2,d.t,-1).mean(0)
            hs,fs=day_sum(hit),day_sum(false)
            bs=day_sum(meanerr)/(weights@np.bincount(di))[:,None]
            H,F,B=hit.sum(0),false.sum(0),err.mean(0)
            for j,name in enumerate(names):
                if j<3:
                    a,=[r for r in ref if (r['year'],r['cap'],r['scenario'],r['model'])==
                        (year,'5',case,['latest','native','both'][j])]
                    np.testing.assert_allclose([H[j],F[j],B[j]],[float(a[k]) for k in ('hits','false','brier')],rtol=0,atol=1e-10)
                scores.append(dict(year=year,scenario=case,model=name,calls=len(rank),absent=absent.sum(),events=len(ev.groups),
                    hits=H[j],false_hours=F[j],u48=48*H[j]-F[j],brier=B[j]))
                for key,select in [('available',~absent),('absent',absent)]:
                    audit.append(dict(year=year,scenario=case,model=name,subset=key,calls=select.sum(),lead24=select[:d.t].sum(),
                        positives=int(d.y[select].sum()),alerts=alert[:,:,j].ravel()[select].sum(),brier=err[select,j].mean(),
                        exclusive_hits=((hit[:,j]>0)&(common[:,j]==0)).sum() if key=='absent' else '',
                        exclusive_false_hours=(F[j]-sharedfalse[:,j].sum()) if key=='absent' else ''))
            for i,j in [(1,3),(3,4),(1,4),(1,2),(3,2),(4,2),(4,0),(0,2)]:
                delta=hit[:,j]-hit[:,i]
                dh=hs[:,j]-hs[:,i]; df=fs[:,j]-fs[:,i]
                row=dict(year=year,scenario=case,baseline=names[i],compare=names[j],added=(delta>0).sum(),
                    lost=(delta<0).sum(),added_by_Bulletin=((delta>0)&(hit[:,0]>0)).sum(),
                    hits=H[j]-H[i],false_hours=F[j]-F[i],u48=48*(H[j]-H[i])-F[j]+F[i],brier_gain=B[i]-B[j])
                for k,draw in [('hits',dh),('false_hours',df),('u48',48*dh-df),('brier_gain',bs[:,i]-bs[:,j])]:
                    row[k+'_lo'],row[k+'_hi']=np.quantile(draw,[.025,.975])
                changes.append(row)
            for ix in range(32):
                m=(hit@2**np.arange(5)==ix)&np.isin(np.arange(d.t),[g[0] for g in ev.groups])
                if m.any():
                    membership.append(dict(year=year,scenario=case,events=m.sum(),**{n:(ix>>i)&1 for i,n in enumerate(names)}))
    check=[r for r in changes if r['scenario']=='available' and r['baseline']=='Native' and r['compare']=='Combined']
    assert [sum(r[k] for r in check) for k in ['added','lost','added_by_Bulletin']]==[18,8,17]
    for k,data in [('scores',scores),('changes',changes),('availability',audit),('event_sets',membership)]:
        save(out/('r1_'+k+'.csv'),data)
    print('Passed original score, coverage, event notice, overlap and slot checks.')
    for x in scores[:5]+scores[10:15]: print(x['year'],x['model'],x['hits'],x['false_hours'],x['u48'],float(x['brier']))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['repo','base','out']: p.add_argument('--'+k,type=Path,required=True)
    run(**{k:v.resolve() for k,v in vars(p.parse_args()).items()})

