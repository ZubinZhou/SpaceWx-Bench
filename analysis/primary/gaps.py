"""Shared stochastic archive scenarios, exact two-run stress bounds, and direct checks."""
from p0common import *
import protocol_data
from copy import copy
from dataclasses import replace
from itertools import combinations
DRAWS=10000
years=['2025','2026']
def prepare(p):
    sys.path[:0]=[str(E.parent),str(E/'controls')]
    from controlled import Controlled
    from spacewx.selection import ridge
    train=list(Controlled('KP').splits())[0].train
    f=ridge(replace(train,x=train.x[:,[0,2]],columns=('native','lead')),.001,True)
    kps=p.panels()
    for name,key in [('Bulletin','latest'),('Combined','both')]:
        pred=p.tasks.entrant.issue(Path(os.environ['TM'])/'base'/(key+'.csv'))[0]
        for d,model in zip(kps,pred):
            np.testing.assert_array_equal(d.ids,model.ids)
            p.comparison.append(d,name,model.p[:,:,-1])
    for tag,d in zip(p.tasks.entrant.PANELS,kps):
        v=p.tasks.entrant.view('fixed',tag.split('-')[1])
        np.testing.assert_array_equal(d.ids,v.ids)
        z=f(replace(train,x=np.column_stack([v.native,d.lead]),columns=('native','lead')))
        p.comparison.append(d,'Always_cal',np.repeat(z[:,None],5,axis=1))
    q=p.tasks.joint_cut(kps[0],5)
    targets=[]
    for orig in p.setup()[0]:
        if orig.task=='D5' and orig.rule=='original':targets.append(orig)
        if orig.task!='KP' or orig.rule!='joint5':continue
        d=kps[1+years.index(orig.period)]
        np.testing.assert_array_equal(d.ids,orig.events.st.d.ids)
        check(q[:,:11],orig.q)
        orig.events.st.d=d;orig.names=d.models
        t=p.rs.alerts(orig,q,0,False)
        neg=p.scoring(t,True)[1]
        t.metrics={'H':t.units,'U':p.objective(t.units,neg,t,'U')}
        targets.append(t)
    return targets
def calendar(year,targets):
    files=read(E/'unified/matrix/out/files.csv')
    archive=read(E/'findings/archive.csv')
    d={};lost=[]
    for t in targets:
        if t.period!=year:continue
        z=[r for r in files if r['period']==year and r['task']==t.task]
        assert list(t.files)==[r['file'] for r in z]
        d[t.task]=[r['slot'] for r in z]
        a,=[r for r in archive if r['year']==year and r['task']==('R1' if t.task=='KP' else 'R2')]
        lost.append([z[int(i)]['slot'] for i in a['gap_ids'].split()])
    assert lost[0]==lost[1]
    slots=sorted(set(d['D5'])|set(d['KP']))
    tm=np.array([s[:16] for s in slots],'datetime64[m]')
    idx=np.array([slots.index(t) for t in lost[0]])
    dif=np.diff(tm).astype(int)
    assert (dif>=720).all()
    lengths=[len(v) for v in np.split(idx,np.flatnonzero(np.diff(tm[idx]).astype(int)>720)+1)]
    return dict(slots=slots,lookup={k:np.array([slots.index(t) for t in v]) for k,v in d.items()},
             broken=dif!=720,measured=np.isin(np.arange(len(slots)),idx),lengths=lengths)
def generate(info,fit,rng):
    n=len(info['slots']); L=np.concatenate([v['lengths'] for v in fit]);rate=len(L)/sum(len(q['slots']) for q in fit)
    runs=rng.poisson(rate*n,DRAWS)
    allowed={r:np.array([k for k in range(n-r+1) if not info['broken'][k:k+r-1].any()]) for r in set(L)}
    mask=np.zeros((DRAWS,n),bool)
    lens=rng.choice(L,size=runs.sum())
    off=0
    for i,m in enumerate(runs):
        for r in lens[off:off+m]:
            opts=allowed[r]
            for attempt in range(1000):
                j=opts[rng.integers(len(opts))]
                if not mask[i,max(j-1,0):j+r+1].any():break
            else:raise RuntimeError('Could not place run')
            mask[i,j:j+r]=True
        off+=m
    assert mask.sum()==lens.sum() and np.array_equal(runs,mask[:,0]+np.sum(mask[:,1:]&~mask[:,:-1],1))
    return mask
def replay_fast(A,coeff):
    D,base=coeff
    lost,j=np.nonzero(A)
    state=np.zeros(len(lost),int)
    for bit in range(D.shape[1].bit_length()-1):
        prev=j-1-bit
        state+=(1<<bit)*((prev>=0)&A[lost,prev])
    changes=D[j,state]
    total=np.empty((len(A),len(base)),int)
    for i,col in enumerate(changes.T):
        total[:,i]=base[i]+np.bincount(lost,weights=col,minlength=len(A)).astype(int)
    return total
def exact(t,coeff,ij):
    # DP on number of files, number of segments and previous loss bits. Both signs in one pass.
    D,b=coeff
    x=np.stack([D[:,:,i]-D[:,:,j] for i,j in ij],axis=-1)
    x=np.concatenate([x,-x],axis=-1)
    n,S,m=x.shape
    K=n*5//100
    L=max(S,2); impossible=-10**8
    a=np.full((K+1,3,L,m),impossible,dtype=np.int32);a[0,0,0]=0
    for idx in range(n):
        u=np.full_like(a,impossible)
        for s in range(L):
            dest=(s*2)%L
            u[:,:,dest]=np.maximum(u[:,:,dest],a[:,:,s])
            add=int(idx in t.cuts or not (s&1))
            u[1:,add:,dest+1]=np.maximum(u[1:,add:,dest+1],a[:-1,:3-add,s]+x[idx,s%S])
        a=u
    hi=a.max((0,1,2))
    base=np.array([b[i]-b[j] for i,j in ij])
    return list(zip(base-hi[m//2:],base+hi[:m//2]))
def stats(z):
    v=z[2:]
    return dict(intact=int(z[0]),actual=int(z[1]),mean=v.mean(),p05=int(np.quantile(v,.05,method='inverted_cdf')),
        p95=int(np.quantile(v,.95,method='inverted_cdf')),change=np.mean(v!=z[0]),mc_se=np.std(v,ddof=1)/np.sqrt(len(v)))
def run():
    p=protocol_data.load()
    trials=prepare(p)
    ref=read(E/'findings/pairs.csv')
    v6=read(Path(os.environ['C6'])/'results/r1_scores.csv')
    cal={y:calendar(y,trials) for y in years}
    design=[];absrows=[];pairs=[];validation=[];joint=[];maskhash=[]
    rng=np.random.default_rng(20261219)
    for year in years:
        info=cal[year];n=len(info['slots'])
        scenarios={}
        for name,train in [('pooled',years),('same',[year]),('cross',[y for y in years if y!=year])]:
            M=generate(info,[cal[z] for z in train],rng)
            scenarios[name]=np.vstack([np.zeros(n,bool),info['measured'],M])
            maskhash.append(dict(year=year,fit=name,digest=hashlib.sha256(M.tobytes()).hexdigest()))
            print(year,name,info['lengths'],n,M.sum(1).mean(),flush=True)
        joint_values={}
        for t in [t for t in trials if t.period==year]:
            kp=t.task=='KP';task='R1' if kp else 'R2'
            print('task',year,task,t.names,flush=True)
            co={m:p.raw(t,v,len(t.names)) for m,v in t.metrics.items()}
            direct=p.replay(t)
            ij=list(combinations(range(11 if kp else 4),2))
            if kp:ij+=[(12,13),(12,11),(11,13)]
            bounds={}
            for m,c in co.items():
                paper_metric='U48' if m=='U' else m
                for (i,j),(lo,hi) in zip(ij,exact(t,c,ij)):
                    bounds[m,i,j]=(lo,hi)
                    if (kp and i>=11) or m=='minusF':continue
                    r,=[q for q in ref if (q['task'],q['year'],q['metric'],q['a'],q['b'],q['pct'],q['runs'],q['rule'])==
                         (task,year,paper_metric,t.names[i],t.names[j],'5','2',t.rule)]
                    assert [int(r[k]) for k in ('low','high')]==[lo,hi],(year,i,j,m,lo,hi)
                    assert int(r['intact'])==c[1][i]-c[1][j]
                    validation.append(dict(year=year,task=task,metric=m,a=t.names[i],b=t.names[j],lo=lo,hi=hi))
            for fit,mat in scenarios.items():
                A=mat[:,info['lookup'][t.task]]
                starts=A.copy(); starts[:,1:] &= ~A[:,:-1]
                if len(t.cuts):starts[:,list(t.cuts)]=A[:,list(t.cuts)]
                gaps=starts.sum(1);lost=A.sum(1);k=t.n*5//100
                inside=(gaps<=2)&(lost<=k)
                design.append(dict(year=year,task=task,fit=fit,n=t.n,cap=k,measured_runs=gaps[1],measured_lost=lost[1],
                    lengths=' '.join(map(str,info['lengths'])),expected_runs=gaps[2:].mean(),expected_lost=lost[2:].mean(),
                    p05_lost=np.quantile(lost[2:],.05),p95_lost=np.quantile(lost[2:],.95),inside_exact=inside[2:].mean()))
                z={m:replay_fast(A,c) for m,c in co.items()}
                z['F']=48*z['H']-z['U'] if kp else -z['minusF']
                if kp:
                    assert (z['F']%3==0).all()
                    for col in ['H','F','U']:assert np.all(z[col][:,13]==z[col][0,13])
                assert np.min(z['F'])>=0 and np.min(z['H'])>=0
                for index in [0,1,2,13,74,200,799,4000,9713,10001]:
                    replay=direct(tuple(map(int,np.flatnonzero(A[index]))))
                    for m in z:np.testing.assert_equal(replay[m],z[m][index])
                for i,s in enumerate(t.names):
                    if kp and i>=11:
                        for ix,tag in [(0,'available'),(1,'slot_gap')]:
                            r,=[q for q in v6 if (q['year'],q['scenario'],q['model'])==(year,tag,s)]
                            assert [int(r[k]) for k in ('hits','false_hours','u48')]==[z[m][ix,i] for m in ('H','F','U')]
                    for m in (['H','F','U'] if kp else ['H','F']):
                        absrows.append(dict(task=task,year=year,fit=fit,service=s,metric=m,**stats(z[m][:,i])))
                for i,j in ij:
                    for m in co:
                        v=z[m][:,i]-z[m][:,j]
                        lo,hi=bounds[m,i,j]
                        assert ((v[inside]>=lo)&(v[inside]<=hi)).all()
                        pairs.append(dict(task=task,year=year,fit=fit,metric=m,a=t.names[i],b=t.names[j],**stats(v),
                            positive=(v[2:]>0).mean(),tie=(v[2:]==0).mean(),negative=(v[2:]<0).mean(),exact_low=lo,exact_high=hi,
                            beyond_exact=np.mean((v[2:]<lo)|(v[2:]>hi))))
                joint_values[task,fit]=z['H'][:,12 if kp else 1]
        for f in scenarios:
            k,l=[joint_values[t,f] for t in ['R1','R2']]
            joint.append(dict(year=year,fit=f,r1_changed=np.mean(k[2:]!=k[0]),r2_changed=np.mean(l[2:]!=l[0]),
                        both_changed=np.mean((k[2:]!=k[0])&(l[2:]!=l[0]))))
    assert len(validation)==232
    for k,v in [('design',design),('services',absrows),('margins',pairs),('bounds',validation),('shared',joint),('hashes',maskhash)]:write('gap_'+k,v)
if __name__=='__main__':run()

