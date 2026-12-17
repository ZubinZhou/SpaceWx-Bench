"""Score your own scheduled forecasts and see which outages change the result."""
import argparse, csv, json, math, hashlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from pathlib import Path
from fractions import Fraction
from intervals import minimize, disconnected, intervals
from outages import chain, stamp, need, combine, solve, runs, np

UNIT=10**8
FIELDS={'schedule':'key,issue,target,lead,reference,fallback',
        'options':'key,rank,report,scheduled,available,prediction',
        'truth':'target,observed'}


def read(root,kind):
    with (Path(root)/(kind+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        stream=csv.DictReader(f,strict=True)
        need(stream.fieldnames==FIELDS[kind].split(','),kind+' columns')
        for j,t in enumerate(stream,2):
            need(None not in t and all(v and v.strip()==v for v in t.values()),kind+' row '+str(j))
            yield t


def number(z,loss):
    q=Decimal(z)
    need(q.is_finite() and len(q.as_tuple().digits)<=28 and q.as_tuple().exponent>=-40 and abs(q)<=10**10 and
         (loss!='brier' or 0<=q<=1),'prediction range')
    return q


def inputs(folder,loss):
    schedule={}
    times={}
    stream={}
    seen=set()
    for r in read(folder,'schedule'):
        k=r['key']
        now=stamp(r['issue'])
        end=stamp(r['target'])
        need(k not in schedule and now<end and (now,end) not in seen,'duplicate or invalid issue')
        seen.add((now,end))
        schedule[k]=(now,end,r['lead'],number(r['reference'],loss),number(r['fallback'],loss))
    need(schedule,'empty roster')
    choices=defaultdict(dict)
    for r in read(folder,'options'):
        k=r['key']
        name=r['report']
        rank=int(r['rank'])
        need(k in schedule and rank>=1 and rank not in choices[k],'unknown use or repeated rank')
        t=stamp(r['scheduled']),stamp(r['available'])
        need(max(t)<=schedule[k][0] and times.setdefault(name,t)==t,'late or inconsistent option')
        need(stream.setdefault(t[0],name)==name,'one stream per run')
        choices[k][rank]=(name,number(r['prediction'],loss))
    need(times,'no eligible versions')
    names=tuple(sorted(times,key=times.get))
    ix={name:i for i,name in enumerate(names)}
    for k,v in choices.items():
        need(sorted(v)==list(range(1,len(v)+1)) and len(set(t[0] for t in v.values()))==len(v),
             'rank hole or repeated release')
        choices[k]=[(ix[v[j][0]],v[j][1]) for j in sorted(v)]
    return schedule,choices,names


def bootstrap(cases,mode,span):
    # Pointwise, nominal, paired calendar-block resampling. One forecast pair per row.
    first=min(z[0] for z in cases).date()
    leads=sorted(set(z[1] for z in cases))
    buckets=defaultdict(lambda:np.zeros((len(leads),2)))
    for issue,h,g in cases:
        buckets[(issue.date()-first).days//span][leads.index(h)]+=(g,1)
    if len(buckets)<8:
        return {'blocks':len(buckets),'interval':None}
    rng=np.random.default_rng(7892+span)
    data=np.stack(list(buckets.values()))
    if mode=='pooled':
        data=data.sum(1,keepdims=True)
    samples=[]
    for _ in range(50):
        q=rng.integers(len(data),size=(100,len(data)))
        totals=data[q].sum(1)
        good=totals[:,:,1].min(1)>0
        samples.extend((totals[good,:,0]/totals[good,:,1]).mean(1)/UNIT)
    interval=np.quantile(samples,[.025,.975]).tolist() if len(samples)>=4950 else None
    return dict(blocks=len(data),draws=len(samples),interval=interval)


def prepare(folder,loss,mode,pin=None):
    """Two schedules sharing a target must use the same outcome. Use UTC timestamps."""
    need(loss in ('mae','brier','mse') and mode in ('pooled','equal'),'metric or averaging')
    expected=seal(folder)
    need(pin is None or pin==expected,'schedule or predictions changed')
    schedule,opts,names=inputs(folder,loss)
    target_pin=digest(Path(folder)/'truth.csv')
    labels={}
    targets={v[1] for v in schedule.values()}
    for row in read(folder,'truth'):
        t=stamp(row['target'])
        v=number(row['observed'],loss)
        need(t not in labels and t in targets and (loss!='brier' or v in (0,1)),'verification target')
        labels[t]=v
    parts=defaultdict(list)
    cases=[]
    totals=Counter()
    raw=defaultdict(lambda:[Decimal(0),Decimal(0)])
    for k,(time,end,lead,ref,back) in sorted(schedule.items()):
        totals[lead]+=1
        if end not in labels:
            continue
        def error(val):
            x=abs(val-labels[end])
            return x if loss=='mae' else x*x
        def gain(val):
            with localcontext() as ctx:
                ctx.prec=70
                return int(((error(ref)-error(val))*UNIT).to_integral_value())
        cand=opts.get(k,[])
        parts[lead].append(([i for i,t in cand],[gain(t) for i,t in cand],gain(back)))
        first=cand[0][1] if cand else back
        cases.append((time,lead,gain(first)))
        raw[lead][0]+=error(ref)
        raw[lead][1]+=error(first)
    need(set(parts)==set(totals),'at least one verified case per lead required')
    order=sorted(parts)
    counts=[len(parts[k]) for k in order]
    weights=([1]*len(counts) if mode=='pooled' else [math.lcm(*counts)//j for j in counts])
    den=UNIT*sum(u*w for u,w in zip(counts,weights))
    pp=[chain(names,parts[k]) for k in order]
    p=combine(pp,weights)
    need(target_pin==digest(Path(folder)/'truth.csv') and expected==seal(folder),'inputs changed')
    return expected, schedule, opts, names, parts, cases, totals, raw, order, counts, weights, den, pp, p


def evaluate(folder,cap,segments,loss='mae',mode='pooled',threshold='0',pin=None):
    need(type(cap) is int and 0<=cap and type(segments) is int and 0<=segments<=cap,'outage bounds')
    threshold=Fraction(str(threshold))
    need(threshold>=0,'negative threshold')
    (expected,schedule,opts,names,parts,cases,totals,raw,order,counts,weights,
     den,pp,p)=prepare(folder,loss,mode,pin)
    need(cap<=len(names),'budget exceeds calendar')
    exact,ids=minimize(p,[cap],[segments])[cap,segments]
    actual=0
    for lead,w in zip(order,weights):
        for indices,scores,fallback in parts[lead]:
            actual+=w*next((q for i,q in zip(indices,scores) if i not in ids),fallback)
    need(exact==actual and expected==seal(folder),'direct replay / seal')
    def worst(q):
        return minimize(q,[cap],[segments])[cap,segments][0]
    separate=sum(w*worst(q) for w,q in zip(weights,pp))
    singleton=type(p)(names,p.gain,{k:v for k,v in p.terms.items() if len(k)==1})
    additive,proxy=minimize(singleton,[cap],[segments])[cap,segments]
    upper=p.value(proxy)
    need(separate<=exact<=upper,'bounds')
    screen=('pass' if Fraction(separate,den)>threshold else
            'fail' if Fraction(upper,den)<=threshold else 'open')
    disconnected_terms=disconnected(p,cap)
    return dict(forecast_sha256=expected,truth_sha256=digest(Path(folder)/'truth.csv'),
                loss=loss,averaging=mode,scheduled=len(schedule),verified=len(cases),
                no_version=len(schedule)-len(opts),versions=len(names),cap=cap,segments=segments,
                threshold=str(threshold),nominal=p.gain/den,minimum=exact/den,
                exact_ratio=[exact,den],passed=Fraction(exact,den)>threshold,
                separate=separate/den,additive=additive/den,replay_additive=upper/den,
                screen=screen,screen_lost=[names[i] for i in proxy],run_additive=not disconnected_terms,
                solver='history' if disconnected_terms else 'intervals',
                used_segments=runs(ids),lost=[names[i] for i in ids],
                by_lead=[dict(lead=k,scheduled=totals[k],verified=n,reference=float(raw[k][0]/n),
                              candidate=float(raw[k][1]/n),gain=pr.gain/(UNIT*n),
                              under_shared_loss=pr.value(ids)/(UNIT*n))
                         for k,n,pr in zip(order,counts,pp)],
                nominal_uncertainty={str(size):bootstrap(cases,mode,size) for size in [28,56]})


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def seal(folder):
    return hashlib.sha256(''.join(digest(Path(folder)/(k+'.csv')) for k in
                                 ['schedule','options']).encode()).hexdigest()


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',type=Path)
    ap.add_argument('--cap',type=int,default=2)
    ap.add_argument('--segments',type=int,default=1)
    ap.add_argument('--loss',choices=['mae','mse','brier'],default='mae')
    ap.add_argument('--mode',choices=['pooled','equal'],default='pooled')
    ap.add_argument('--threshold',default='0')
    ap.add_argument('--seal',action='store_true')
    ap.add_argument('--pin')
    ap.add_argument('--out',type=Path)
    ap.add_argument('--html',type=Path,help='write a self-contained readable report')
    args=ap.parse_args()
    if args.seal:
        inputs(args.folder,args.loss)
        print(seal(args.folder))
    else:
        report=evaluate(args.folder,args.cap,args.segments,args.loss,args.mode,args.threshold,args.pin)
        text=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
        if args.html:
            from display_report import render
            with args.html.open('x',encoding='utf8',newline='') as fd:
                fd.write(render(report))
        if args.out:
            with args.out.open('x',encoding='utf8',newline='') as fd:
                fd.write(text)
        print(text,end='')
