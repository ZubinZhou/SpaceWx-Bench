"""Independently reconstruct study intervals, old contrasts and parameter provenance."""
from pathlib import Path
import csv, json, hashlib, sys
import numpy as np

HERE=Path(__file__).resolve().parent
LEGACY=HERE.parent/'linked'


def read(f):
    with f.open() as stream:
        return list(csv.DictReader(stream))


def load(f):
    return json.loads(f.read_bytes())


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def check(value,why):
    if not value:
        raise ValueError(why)


def weights(y,b):
    n=14 if b==28 else 7
    rng=np.random.default_rng(121693*10000+y+b*10000)
    ids=rng.integers(0,n,(10000,n))
    M=np.zeros((10001,14),np.float64)
    M[0]=1
    for t in range(n):
        np.add.at(M,(np.arange(1,10001),ids[:,t]),1)
    return M if n==14 else M[:,:7].repeat(2,axis=1)


def audit(data,results):
    old=load(LEGACY/'data/sealed.json')|load(LEGACY/'route/sealed.json')
    allfits=load(data/'sealed.json')
    auth=load(data/'receipts.json')
    p=load(data/'parameters.json')
    err=load(data/'errors.json')
    check(len(allfits)==232 and len(auth)==144 and set(auth)==set(p)==set(err) and
          set(auth)<=set(allfits) and 0<=min(err.values())<=max(err.values())<3e-5,'new fits')
    for key,(bundle,forecast) in allfits.items():
        if key not in auth:
            check(old[key]==bundle,'old bundle')
            continue
        tag=auth[key]
        path=data/'weights'/(key+'.npz')
        check(sha(path)==p[key] and tag['predictions']==forecast and tag['bundle']==bundle and
              all(sha(HERE/f)==token for f,token in tag['code'].items()),'checkpoint')
        with np.load(path,allow_pickle=False) as w:
            check(all(k.endswith(('.weight','.bias')) and w[k].dtype==np.float32
                      and np.isfinite(w[k]).all() for k in w) and
                  sum(w[k].size for k in w)==tag['parameters']==20105,'numeric parameters only')
    loss=read(data/'loss.csv')
    warn=read(data/'alarms.csv')
    perf=read(results/'sensitivity.csv')
    linked=read(LEGACY/'results/route_bands.csv')
    count=0
    for r in linked:
        if r['question']!='route' or r['state']!='all' or r['learner'] not in ['TCN','s11','s37','s71']:
            continue
        key='O'+r['base']+'-O'+r['candidate']
        candidates=[t for t in perf if t['group']=='all' and t['period']==r['period']
                    and t['event']==r['event'] and t['contrast']==key]
        if not candidates:
            continue
        q='delta' if r['learner']=='TCN' else 'seed'+r['learner'][1:]
        check(len(candidates)==1 and abs(float(candidates[0][q])-float(r['gain']))<1.1e-8,'old gain')
        count+=1
    check(count==72,'matched effects')
    for span in (28,56):
        matrices={y:weights(y,span) for y in [1993,1994,1995,1996,2022,2023,2024,2025]}
        for family,tables in [('heads',132),('alerts',70)]:
            summaries=read(results/(family+'.csv'))
            check(len(summaries)==tables,'family size')
            values=[]
            for row in summaries:
                start=int(row['period'][:4])
                years=range(start+int(family=='alerts'),start+4)
                arr=np.zeros((len(years)*14,2))
                if family=='heads':
                    def diff(rec):
                        a,b=row['contrast'].split('-')
                        def val(k):
                            if len(k)==2:
                                return float(rec[k])
                            return float(rec[k[0]+k[1]])-float(rec[k[0]+k[2]])
                        return val(a)-val(b)
                    for t in loss:
                        y=int(t['year'])
                        if y in years and t['event']==row['event']:
                            arr[years.index(y)*14+int(t['block'])]+=[1000*diff(t),int(t['n'])]
                else:
                    m=row['metric']
                    den='neg' if m=='FPR' else 'first' if 'first' in m else 'all'
                    num='fp' if m=='FPR' else m
                    for t in warn:
                        y=int(t['year'])
                        if y not in years or t['model'][0]!=row['head']:
                            continue
                        z=arr[years.index(y)*14+int(t['block'])]
                        if t['model'][1]=='H':
                            z+=[100*int(t[num]),int(t[den])]
                        if t['model'][1]==row['base']:
                            z[0]-=100*int(t[num])
                sums=sum(matrices[y]@z for y,z in zip(years,arr.reshape(len(years),14,2)))
                with np.errstate(invalid='ignore'):
                    values.append(sums[:,0]/sums[:,1])
                q=arr.reshape(len(years),14,2).sum(1)
                omit=q.sum(0)-q
                low,high=min(omit[:,0]/omit[:,1]),max(omit[:,0]/omit[:,1])
                check(abs(low-float(row['delete_min']))<1e-7 and abs(high-float(row['delete_max']))<1e-7,'deletions')
            V=np.stack(values)
            mid=V[:,0]
            ok=np.isfinite(V[:,1:]).all(0)
            X=V[:,1:][:,ok]
            scale=X.std(1,ddof=1)
            critical=np.percentile((abs(X.T-mid)/scale).max(1),95)
            for key,u in [('delta',mid),('lo'+str(span),mid-critical*scale),('hi'+str(span),mid+critical*scale)]:
                check(max(abs(u-np.array([float(t[key]) for t in summaries])))<1.e-7,'family '+family)
            print(family,span,len(mid),int(ok.sum()),round(critical,6))
    print('legacy matched',count)


if __name__=='__main__':
    audit(*map(Path,sys.argv[1:]))
