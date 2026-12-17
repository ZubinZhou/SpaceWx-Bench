"""Independent literal event scan, order-statistic and count check. Export aggregates and parameters."""
import csv, json, datetime as dt, argparse, hashlib
from pathlib import Path
import numpy as np
from verify_heads import load_year, hours, YEARS, sha, digest, check, HERE

MODELS = ['OS','OL','OH','AS','AL','AH','NS','NL','NH','TS','TH']
SEEDS = [11,37,71]


def read(f):
    with f.open() as stream:
        return list(csv.DictReader(stream))


def audit(a):
    files = json.loads((a.out/'sealed.json').read_bytes())
    scores = read(a.out/'loss.csv')
    events = read(a.out/'alarms.csv')
    pairs = read(a.out/'matches.csv')
    thresholds = read(a.out/'cuts.csv')
    params, receipts, errors = {}, {}, {}
    (a.out/'weights').mkdir()
    checks, old = 0, None
    for y in YEARS:
        bank = {}
        cpu = json.loads((a.verified/f'{y}.json').read_bytes())
        for code in MODELS:
            values=[]
            for seed in ([11] if code[0]=='T' else SEEDS):
                alg = {'O':'tcn','T':'tree'}.get(code[0],code[0])
                name = f'{y}_{alg}_{code[1]}_{seed}'
                folder = a.new if alg in ('A','N') else a.last if code=='OL' else a.trees
                source = folder/(name+'.npz')
                with np.load(source,allow_pickle=False) as ck:
                    v=ck['p']
                    values.append(v)
                    check([sha(source),digest(v)]==files[name],'sealed')
                    if alg in ('A','N'):
                        f=a.out/'weights'/source.name
                        only={k:ck[k] for k in ck if k.endswith(('.weight','.bias'))}
                        check(len(only)==len(ck.files)-1 and sum(q.size for q in only.values())==20105,'weights only')
                        np.savez(f,**only)
                        params[name]=sha(f)
                        receipts[name]=json.loads(source.with_suffix('.json').read_bytes())
                        errors[name]=cpu[name][1]
                    if alg!='tree':
                        bank[code+str(seed)]=v
            bank[code]=sum(values)/len(values)
        n=hours(y)
        now=load_year(a.cache,y,n)[:,0]
        starts={i for i in range(24,n) if now[i]<=-50 and min(now[i-24:i])>-50}
        issues=list(range(48,n-24,3))
        active=[int(now[u-2]<=-50) for u in issues]
        outcomes=np.array([[any(j in starts for j in range(u,u+24)),min(now[u:u+24])<=-50,
                            any(j in starts for j in range(u+6,u+30))] for u in issues],dtype=int)
        for rec in scores:
            if int(rec['year'])!=y:
                continue
            j=['entry','presence','ahead'].index(rec['event'])
            index=[i for i,u in enumerate(issues) if active[i]==int(rec['active'])
                   and u//24//28==int(rec['block']) and (j!=2 or u+30<=n)]
            check(len(index)==int(rec['n']) and sum(outcomes[index,j])==int(rec['positives']),'loss group')
            for key,p in bank.items():
                cost=np.linalg.norm(p[index,j]-outcomes[index,j])**2
                check(abs(cost-float(rec[key]))<1e-10,'Brier')
                checks+=1
        if y-1 in YEARS:
            eligible=[i for i,u in enumerate(issues) if u+29<n]
            first={i:next((k for k in range(issues[i]+6,issues[i]+30) if k in starts),None) for i in eligible}
            reachable=sorted(set(first.values())-{None})
            chains={t for j,t in enumerate(reachable) if j==0 or t-reachable[j-1]>72}
            cut={r['model']:r for r in thresholds if int(r['test'])==y}
            detected={}
            for code in MODELS:
                ref=old[code]
                k=len(ref)//20
                bar=sorted(ref)[len(ref)-1-k]
                check(bar==float(cut[code]['threshold']) and int(cut[code]['neg'])==len(ref)
                      and sum(v>bar for v in ref)==int(cut[code]['fp'])<=k,'previous-year cutoff')
                called={i for i in eligible if bank[code][i,2]>bar}
                hits={t:0 for t in reachable}
                for i in sorted(called,reverse=True):
                    if first[i] is not None:
                        hits[first[i]]=first[i]-issues[i]
                detected[code]=hits
                block=[r for r in events if int(r['year'])==y and r['model']==code]
                check(len(block)==14,'blocks')
                for obs in block:
                    b=int(obs['block'])
                    ids={i for i in eligible if issues[i]//672==b}
                    neg={i for i in ids if first[i] is None}
                    expected=dict(n=len(ids),neg=len(neg),alerts=len(ids&called),fp=len(neg&called))
                    for tag,group in [('all',reachable),('first',chains)]:
                        xs=[hits[t] for t in group if t//672==b]
                        expected[tag]=len(xs)
                        for h in [6,18]:
                            expected[tag+str(h)]=sum(v>=h for v in xs)
                    check(all(int(obs[k])==val for k,val in expected.items()),'alerts')
                    checks+=len(expected)
            for rec in pairs:
                if int(rec['year'])!=y:
                    continue
                universe=set(reachable) if rec['group']=='all' else chains
                a1,a2=[{k for k,v in detected[rec['head']+t].items() if v>=int(rec['lead'])}&universe
                       for t in [rec['base'],'H']]
                check([len(a1&a2),len(a1-a2),len(a2-a1),len(universe-(a1|a2))]==
                      [int(rec[q]) for q in ('both','lost','added','neither')],'discordances')
                checks+=4
        deadline=dt.datetime(y,12,5)
        use=[i for i,u in enumerate(issues) if not outcomes[i,2]
             and dt.datetime(y,1,1)+dt.timedelta(hours=u+31)<deadline]
        old={m:[bank[m][i,2] for i in use] for m in MODELS}
    check(len(receipts)==144 and len(files)==232 and len(thresholds)==66,'complete')
    for name,value in [('parameters',params),('receipts',receipts),('errors',errors)]:
        (a.out/(name+'.json')).open('x').write(json.dumps(value,sort_keys=True)+'\n')
    print('independent checks',checks,'max error',max(errors.values()))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for key in ['cache','trees','last','new','verified','out']:
        ap.add_argument(key,type=Path)
    audit(ap.parse_args())
