"""Replay raw services and decisions and cross-check extrema in reverse calendar order."""
from pathlib import Path
import sys, csv, json, math
from fractions import Fraction
from collections import defaultdict, Counter
from panels import instances, HOURS, stamp, timedelta, CLOCKS, PANELS, SCALE
from intervals import intervals, disconnected
from outages import Problem, combine, constrained, solve, need
from feeds import ledger, radio_inputs, rows, table

ALTS=['direct','previous','chain']


def optimum(p,caps,cuts):
    n=p.n
    q=Problem(tuple(reversed(p.reports)),p.gain,
              {tuple(n-i-1 for i in ids):a for ids,a in p.terms.items()})
    stops={n-i for i in cuts}
    if not disconnected(q,max(caps),stops):
        sol=intervals(q,caps,cuts=stops)
        sol.update(intervals(q,caps,cuts=stops,unrestricted=True))
    else:
        sol=constrained(q,caps,cuts=stops)
        sol.update({(k,'free'):v for k,v in solve(q,caps).items()})
    return sol


def original(book,panel,key):
    task,scope,y,c,policy=key
    if task=='D6':
        days=panel.keys('triples')
        def score(lead,lost):
            total=0
            for d in days:
                if d not in lost:
                    normal,missing,prior=panel.groups[d][lead]
                    val=missing if policy=='never' and prior in lost else normal
                    total+=val['x']-val['direction']
            return total
        return score
    groups=[]
    for h in HOURS:
        group=[]
        for r in book[y,c,h]:
            if scope=='choice' and y=='2025' and stamp(r['target'])+timedelta(hours=4)>=stamp('2025-12-05T00:00:00Z'):
                continue
            ref=r['cal' if scope=='choice' else 'matched']
            t=r['truth']
            row=[(k,round(SCALE*((ref-t)**2-(v-t)**2))) for k,_,v in
                 r['options'][:[1,2,None][ALTS.index(policy)]]]
            group.append(row)
        groups.append(group)
    def score(j,lost):
        total=0
        for options in groups[j]:
            for k,v in options:
                if k not in lost:
                    total+=v
                    break
        return total
    return score


def transfer(records,tests):
    for t in tests:
        def candidates(y,method):
            data=[r for r in records if r['sample']=='choice' and r['period']==y and
                  all(r[j]==t[j] for j in ('rate','clock','segments'))]
            need(len(data)==3,'candidate coverage')
            return {r['policy']:Fraction(int(r[method+'_num']),int(r['denominator'])) for r in data}
        early=candidates('2025',t['method'])
        pick=sorted(early,key=lambda j:(-early[j],ALTS.index(j)))[0]
        limit=Fraction(t['threshold'])
        need(pick==t['train_best'] and abs(float(early[pick])-float(t['train_score']))<1.e-9,'rank')
        if early[pick]<=limit:
            pick='base'
        later=candidates('2026','shared')
        bound=later.get(pick,0)
        cost=max(0,max(later.values()))-bound
        base=candidates('2026','nominal').get(pick,0)
        need(t['choice']==pick and int(t['clears'])==int(bound>limit) and
             all(abs(float(v)-float(t[k]))<1.e-9 for v,k in [(bound,'worst'),(cost,'gap'),(base,'normal')]),'transfer')
    need(len(tests)==405,'transfer grid')


def check(root,out,prior):
    source=root/'data'
    book=ledger(source,root)
    panel=radio_inputs(source)['N24']
    curves=list(rows(root/'grid/curves.csv'))
    witness=json.loads((root/'grid/witnesses.json').read_bytes())
    legacy=list(rows(prior))
    total,old,certs=0,0,[]
    for key,parts,counts,gaps in instances(source,root):
        task,sample,y,c,policy=key
        names=parts[0].reports
        weights=[1,1,1] if task=='D6' else list(reversed(counts))
        den=2*sum(counts) if task=='D6' else 2*math.prod(counts)*(SCALE//1000)
        shared=combine(parts,weights)
        singles=Problem(names,shared.gain,{k:v for k,v in shared.terms.items() if len(k)==1})
        fn=original(book,panel,key)
        need(list(names)==witness['rosters']['/'.join(key[:-1])],'roster')
        subset=[t for t in curves if tuple(t[k] for k in ['task','sample','period','clock','policy'])==key]
        for adjacency in sorted(set(t['adjacency'] for t in subset)):
            rows1=[t for t in subset if t['adjacency']==adjacency]
            caps=sorted({int(t['cap']) for t in rows1})
            cuts=set(gaps if adjacency=='clock' else [])
            sol=[optimum(q,caps,cuts) for q in [shared,singles,*parts]]
            certs.append(dict(task=task,sample=sample,period=y,clock=c,policy=policy,adjacency=adjacency,
                         terms=len(shared.terms),width=shared.width,disconnected=len(disconnected(shared,max(caps),cuts))))
            for t in rows1:
                b=t['segments'] if t['segments']=='free' else int(t['segments'])
                k=int(t['cap'])
                masks=witness['indices'][t['key']]
                for mask,a in zip(masks,sol):
                    ns=sum(j-1 not in mask or j in cuts for j in mask)
                    need(len(set(mask))==len(mask)<=k and (b=='free' or ns<=b),'mask')
                def direct(mask,lead):
                    return fn(lead,{names[i] for i in mask})
                def weighted(masks):
                    return sum(w*direct(mask,j) for j,(w,mask) in enumerate(zip(weights,masks)))
                joint,single=masks[:2]
                vec=[a[k,b][0] for a in sol]
                sep=sum(u*w for u,w in zip(vec[2:],weights))
                need(len(masks)==len(parts)+2 and weighted([joint]*len(parts))==vec[0]==int(t['shared_num'])
                     and singles.value(single)==vec[1]==int(t['additive_num'])
                     and weighted(masks[2:])==sep==int(t['separate_num'])
                     and weighted([single]*len(parts))==int(t['replay_additive_num'])
                     and weighted([[]]*len(parts))==int(t['nominal_num']) and den==int(t['denominator']),'direct')
                if b=='free' and sample=='scheduled' and adjacency=='eligible' and t['rate']!='probe' and policy!='previous':
                    match=[u for u in legacy if u['task']==task and u['period']==y and u['scope']==c and u['policy']==policy
                           and u['weights']=='1'*len(parts) and u['pct']==t['rate'] and float(u['cost'])==0
                           and u['reference']==('matched' if task=='Kp' else 'persistence')]
                    if len(match)==1:
                        need(abs(float(match[0]['exact'])-float(t['shared']))<1e-8,'legacy')
                        old+=1
                total+=1
    need(total==len(curves)==len(witness['indices'])==1300 and old>0,'panels')
    transfer(curves,list(rows(root/'grid/transfer.csv')))
    table(out/'structure.csv',certs)
    print(total,old,len(certs),Counter(t['task'] for t in certs if int(t['disconnected'])))


if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))
