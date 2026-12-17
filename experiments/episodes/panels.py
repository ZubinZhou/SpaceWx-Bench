"""Historical panels. Precomputed eligible reports and common policy grids."""
from pathlib import Path
import sys, math
from datetime import timedelta
from outages import HERE, stamp, runs, constrained, chain, Problem, solve, combine, need
from feeds import (issue, install, ledger, radio_inputs, solar, CLOCKS, SCALE, PANELS,
                   rows, table, save, load)
from grid import measures
from fractions import Fraction
from itertools import product

POLICIES=('direct','previous','chain')
FRACTIONS=(0,1,5,10)
LIMITS=(1,2,3,4)
METHODS=('shared','separate','additive')
HOURS=(24,48)


def compile_kp(groups, control, policy):
    depth=dict(direct=1,previous=2,chain=None)[policy]
    slots={}
    for group in groups:
        for rec in group:
            for name,t,p in rec['options']:
                need(slots.setdefault(name,t)==t and t<=rec['issue'] and 0<=p<=1,'timing')
    names=tuple(sorted(slots,key=lambda k:(slots[k],k)))
    need(len(set(slots.values()))==len(names),'ambiguous schedule')
    index={x:i for i,x in enumerate(names)}
    splits=[i for i in range(1,len(names)) if
            stamp(slots[names[i]])-stamp(slots[names[i-1]])!=timedelta(hours=12)]
    parts=[]
    for arr in groups:
        uses=[]
        for rec in arr:
            y=rec['truth']
            baseline=rec[control]
            opts=rec['options'][:depth]
            uses.append(([index[k] for k,_,_ in opts],
                     [round(SCALE*((baseline-y)**2-(q-y)**2)) for _,_,q in opts],0))
        parts.append(chain(names,uses))
    return parts,tuple(map(len,groups)),splits


def instances(data,out):
    book=ledger(data,out)
    for yr,clock in product(PANELS,CLOCKS):
        groups=[book[yr,clock,h] for h in HOURS]
        for sample,control in [('scheduled','matched'),('choice','cal')]:
            gen=groups
            if sample=='choice' and yr=='2025':
                gen=[[z for z in group if stamp(z['target'])+timedelta(hours=4)
                      <stamp('2025-12-05T00:00:00Z')] for group in groups]
            for policy in POLICIES:
                ps,counts,gaps=compile_kp(gen,control,policy)
                yield ('Kp',sample,yr,clock,policy),ps,counts,gaps
    panel=radio_inputs(data)['N24']
    for policy in ('next','never'):
        ps,counts=solar(panel,'triples',policy)
        yield ('D6','scheduled','N24','triples',policy),ps,counts,[]


def surfaces(parts,counts,task,caps,split):
    weights,den=measures(task,counts,(1,)*len(parts))
    p=combine(parts,weights)
    single=Problem(p.reports,p.gain,{k:z for k,z in p.terms.items() if len(k)==1})
    allp=[p,single,*parts]
    free=[solve(z,caps) for z in allp]
    for continuity,breaks in [('eligible',[])]+([('clock',split)] if task=='Kp' else []):
        if continuity=='eligible' or breaks:
            values=[constrained(z,caps,LIMITS,breaks) for z in allp]
        for k in caps:
            for b in (*LIMITS,'free'):
                make=[(a[k] if b=='free' else v[k,b]) for a,v in zip(free,values)]
                (exact,mask),(add,one)=make[:2]
                sep=sum(w*u[0] for w,u in zip(weights,make[2:]))
                need(sep<=exact and exact<=p.gain and exact>=free[0][k][0],'nesting')
                need(b=='free' or b<k or exact==free[0][k][0],'vacuous constraint')
                if b==1 and continuity=='eligible':
                    need(runs(mask)<=1,'single block')
                yield (continuity,b,k,den,p.gain,exact,sep,add,p.value(one),
                       [mask,one]+[q[1] for q in make[2:]],runs(mask,breaks))


def grid(inst,out):
    records=[]
    masks={}
    roster={}
    for key,parts,counts,gaps in inst:
        task,sample,yr,clock,policy=key
        names=parts[0].reports
        n=len(names)
        label='/'.join(key[:-1])
        need(roster.setdefault(label,names)==names,'policy universe')
        caps={n*f//100:str(f) for f in FRACTIONS}
        if sample=='scheduled' and task=='Kp':
            caps[10 if yr=='2025' else 8]='probe'
        for mode,b,k,den,gain,v,lo,lin,play,witness,nseg in surfaces(parts,counts,task,sorted(caps),gaps):
            if sample!='scheduled' and mode=='clock':
                continue
            idx=str(len(records))
            masks[idx]=witness
            nums=dict(nominal=gain,shared=v,separate=lo,additive=lin,replay_additive=play)
            records.append(dict(key=idx,task=task,sample=sample,period=yr,clock=clock,policy=policy,
                         adjacency=mode,breaks=len(gaps),reports=n,uses='/'.join(map(str,counts)),
                         rate=caps[k],cap=k,segments=b,lost=len(witness[0]),used_segments=nseg,
                         **{k:f'{q/den:.9f}' for k,q in nums.items()},
                         denominator=den,**{k+'_num':q for k,q in nums.items()}))
        print(*key,n,len(gaps),len(records),flush=True)
    table(out/'curves.csv',records)
    save(out/'witnesses.json',dict(rosters=roster,indices=masks))
    return records


def choose(records,folder):
    data={(r['period'],r['clock'],r['policy'],r['rate'],str(r['segments'])):r
          for r in records if r['sample']=='choice'}
    ans=[]
    for c,f,b,t in product(CLOCKS,['1','5','10'],['1','2','3','4','free'],(0,25,50)):
        def val(policy,method,y='2025'):
            if policy=='base':
                return Fraction(0)
            r=data[y,c,policy,f,b]
            return Fraction(r[method+'_num'],r['denominator'])
        opts=list(POLICIES)
        best=max(val(o,'shared','2026') for o in opts+['base'])
        for m in METHODS:
            winner=max(opts,key=lambda o:val(o,m))
            margin=val(winner,m)
            pick=winner if margin>Fraction(t,100) else 'base'
            after=val(pick,'shared','2026')
            ans.append(dict(clock=c,rate=f,segments=b,threshold=t/100,method=m,choice=pick,
                      train_best=winner,train_score=f'{float(margin):.9f}',
                      normal=f"{float(val(pick,'nominal','2026')):.9f}",
                      worst=f'{float(after):.9f}',gap=f'{float(best-after):.9f}',
                      clears=int(after>Fraction(t,100))))
    table(folder/'transfer.csv',ans)


def main(root,archive):
    root.mkdir(exist_ok=False,parents=True)
    source=root/'data'
    install(archive,source)
    issue(source,root)
    dest=root/'grid'
    dest.mkdir()
    records=grid(instances(source,root),dest)
    choose(records,dest)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
