"""Offline retrospective audit. Run with assertions enabled, from this folder."""
import sys,csv,hashlib
from pathlib import Path
from functools import lru_cache
from itertools import combinations
from time import perf_counter
from types import SimpleNamespace as Obj
here=Path(__file__).resolve().parent
repo=here.parents[2]
cert=repo/'experiments/certify'
sys.path.insert(0,str(cert))
from tasks import kp,unit,np,contrast
from guarantees import check,compile_scores,opt,reverse
from local_bounds import span,segments,group_days

def read(name):
    with (cert/'tables'/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

def save(name, rows):
    with (here/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def scoring(t,chain):
    ev=t.events
    d=ev.st.d
    def any_alert(use,label):
        source=d.ids if chain else d.ids[:,:1]
        keys=sorted(set(map(int,source[use].flat))-{-1})
        alerts=np.zeros((1<<len(keys),d.m),bool)
        for j in use:
            rank=np.full(len(alerts),4)
            for x in range(min(source.shape[1],d.length[j])):
                retained=(np.arange(len(rank)) & (1<<keys.index(int(source[j,x]))))==0
                rank[retained & (rank==4)]=x
            alerts |= ev.alert[j,rank]
        return unit(keys,alerts,label)
    hits=[]
    for g,label in zip(ev.groups,ev.names):
        u=any_alert([i+off for off,h in [(0,24),(d.t,48)] for i in g if h-3*(i-g[0])>=12],label)
        if chain:
            v=t.units[len(hits)]
            assert v.keys==u.keys and np.array_equal(v.v,u.v)
        hits.append(u)
    neg=[]
    for i in np.where(d.y[:d.t]==0)[0]:
        u=any_alert([i,i+d.t],d.target[i])
        u.v *= -3
        neg.append(u)
    return hits,neg

def objective(hits,neg,t,key):
    if key=='H':return hits
    if key=='minusF':return neg
    return [Obj(keys=u.keys,label=u.label,v=u.v*48*(1+int(key=='Uplus' and p>=21)))
            for u,p in zip(hits,t.events.peak)] + neg

def player(t,chain):
    ev=t.events
    d=ev.st.d
    @lru_cache(None)
    def replay(ids):
        check(t,ids)
        if chain:
            z=ev.replay(ids)
            return np.array([[z[n][k] for n in t.names] for k in ('all','strong','false')])
        # Independent replay using only the first version or terminal probability.
        primary=d.ids[:,0]
        pos=np.where((primary<0)|np.isin(primary,ids),4,0)
        alert=ev.alert[np.arange(len(primary)),pos].reshape(2,d.t,d.m)
        false=3*(alert.any(0)&(d.y[:d.t,None]==0)).sum(0)
        notice=np.where(alert[:,ev.idx,:],np.array([24,48])[:,None,None]-ev.delta[None,:,None],-1000).max(0)
        hit=np.maximum.reduceat(notice,ev.reduce,axis=0)>=12
        return np.stack((hit.sum(0),hit[ev.peak>=21].sum(0),false))
    return replay

def score(stats,key):
    h,s,f=stats
    return {'H':h,'U':48*h-f,'Uplus':48*(h+s)-f,'minusF':-f}[key]

def ids(x):return ' '.join(map(str,x))
def endpoints(t,key,units,ab,play,chain):
    # Two independent optimizers, plus alert-level replay.
    p=compile_scores(t,units)
    rt=Obj(**vars(t))
    # Reverse implementation expects a nonempty scope. Pad constants with a dummy bit.
    rt.units=[u if u.keys else unit([0],np.repeat(u.v,2,axis=0),u.label) for u in units]
    rev=reverse(rt,list(zip(*ab)))
    def endpoint(pr,high,i,j=None):
        v,x=opt(t,pr,high)
        stats=play(x)
        z=score(stats,key)
        assert v==(z[i] if j is None else z[i]-z[j])
        return v,ids(x),stats
    solo=[[endpoint(p[n],h,i) for h in (False,True)] for i,n in enumerate(t.names)]
    out=[]
    for ix,(i,j) in enumerate(zip(*ab)):
        a,b=t.names[i],t.names[j]
        d=contrast(p[a],p[b])
        lo,left,stats=endpoint(d,False,i,j)
        hi,right,_=endpoint(d,True,i,j)
        assert rev[ix]==(lo,hi)
        assert lo<=d.gain<=hi
        single=solo[i][0][0]-solo[j][1][0]
        assert single<=lo
        out.append(dict(period=t.period,key=key,chain=int(chain),a=a,b=b,intact=d.gain,
            soloA=solo[i][0][0],soloB=solo[j][0][0],maxB=solo[j][1][0],
            min_diff=solo[i][0][0]-solo[j][0][0],independent=single,low=lo,high=hi,
            H_a=stats[0,i],H_b=stats[0,j],S_a=stats[1,i],S_b=stats[1,j],
            F_a=stats[2,i],F_b=stats[2,j],low_ids=left,high_ids=right,
            minA_ids=solo[i][0][1],minB_ids=solo[j][0][1],maxB_ids=solo[j][1][1]))
    return out

def main():
    assert __debug__
    freeze=(here/'FREEZE.txt').read_text().splitlines()
    assert hashlib.sha256((here/'PLAN.md').read_bytes()).hexdigest()==freeze[1].lower()
    # The source commit identifies the input edition, not this distribution.
    assert freeze[2]=='37c82b3dbc18b041c2b1974313445eb8c45d9792'
    old=read('pairs')+read('sensitivity')+read('utility')
    protocols=[]; methods=[]; budget=[]; files=[]; times=[]
    obs={(r['period'],r['a'],r['b'],int(r['cap'])):r for r in read('budgets')}
    for rate,join,first in [(5,0,False),(5,0,True),(5,7,False),(5,7,True),(1,0,False),(10,0,False)]:
        for t in kp(rate=rate,join=join,first=first):
            default=(rate,join,first)==(5,0,False)
            if default:
                files.extend(dict(period=t.period,index=i,file=f,cut=int(i in t.cuts),calendar=t.calendar)
                             for i,f in enumerate(t.files))
                cache={mode:(scoring(t,mode),player(t,mode)) for mode in (True,False)}
                assert np.array_equal(cache[True][1](()),cache[False][1](()))
            for key,rule in ([('H',t.rule),('U','utility-0'),('Uplus','utility-1'),('minusF','false')] if default else [('H',t.rule)]):
                rows=[r for r in old if r['period']==t.period and r['rule']==rule]
                if key=='minusF':
                    pairs=list(combinations(range(6),2))
                else:
                    pairs=[(t.names.index(r['a']),t.names.index(r['b'])) for r in rows]
                assert len(pairs)==len({tuple(sorted(x)) for x in pairs})==15
                ab=np.array(pairs).T
                if default:
                    units=objective(*cache[True][0],t,key)
                    start=perf_counter()
                    out=endpoints(t,key,units,ab,cache[True][1],True)
                    protocols.extend(out)
                    times.append(dict(period=t.period,key=key,stage='both_exact_and_replay',seconds=perf_counter()-start))
                    if key in ('H','U'):
                        bare=objective(*cache[False][0],t,key)
                        alt=endpoints(t,key,bare,ab,cache[False][1],False)
                        protocols.extend(alt)
                        assert all(l['intact']==r['intact'] for l,r in zip(out,alt))
                    if key=='minusF':continue
                    for r,s in zip(rows,out):
                        assert all(int(r[k])==s[k] for k in ['intact','low','high'])
                        if key=='H':assert int(r['separate'])==s['independent']
                else:
                    units=t.units
                start=perf_counter()
                sp=span(t,units,ab)
                day=span(t,list(group_days(units)),ab)[-1]
                times.append(dict(period=t.period,key=rule,stage='span_and_day',seconds=perf_counter()-start))
                start=perf_counter()
                seg=segments(t,units,ab)
                times.append(dict(period=t.period,key=rule,stage='segments',seconds=perf_counter()-start))
                for j,r in enumerate(rows):
                    best,lo=int(r['best']),int(r['low'])
                    independent=out[j]['independent'] if default else int(r['separate'])
                    combo=max(best,sp[-1,j])
                    strongest=max(combo,day[j],seg[j],independent)
                    assert strongest<=lo
                    methods.append(dict(period=t.period,rule=rule,a=r['a'],b=r['b'],intact=r['intact'],
                        independent=independent,old=best,span=sp[-1,j],combined=combo,day=day[j],segment=seg[j],
                        strongest=strongest,exact=lo))
                    if default and key=='H':
                        running=int(r['intact'])
                        for k in range(t.cap+1):
                            b=obs[t.period,r['a'],r['b'],k]
                            running=min(running,int(b['greedy']))
                            assert sp[k,j]<=int(b['exact'])<=running
                            budget.append(dict(period=t.period,a=r['a'],b=r['b'],cap=k,span=sp[k,j],
                                         greedy=b['greedy'],prefix=running,exact=b['exact']))
                print(t.period,rule,'verified',flush=True)
    assert (len(methods),len(protocols),len(budget))==(240,180,930)
    for name,rows in [('methods',methods),('protocols',protocols),('budget',budget),('calendar',files),('timing',times)]:
        save(name,rows)

if __name__=='__main__':main()
