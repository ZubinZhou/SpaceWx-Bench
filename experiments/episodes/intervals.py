"""Run-additivity test and exact run scheduling. See INTERVALS.md."""
from outages import runs, constrained, need, np


def disconnected(p, k, cuts=()):
    cuts=set(cuts)
    return [term for term in p.terms if len(term)<=k and
            (len(term)!=1+term[-1]-term[0] or any(i in cuts for i in term[1:]))]


def intervals(p,caps,limits=(1,2,3,4),cuts=(),unrestricted=False,max_bytes=500_000_000):
    need(caps and limits and all(type(k) is int and 0<=k<=p.n for k in caps)
         and all(type(b) is int and b>=0 for b in limits),'caps')
    cuts=set(cuts)
    n=p.n
    K=max(caps)
    B=1 if unrestricted else min(K,max(limits))
    need(all(type(j) is int and 0<j<n for j in cuts),'cuts')
    need(not disconnected(p,K,cuts),'damage connects separated runs')
    need(sum(abs(t) for t in p.terms.values())<2**60,'overflow')
    need((n+1)*(K+1)*(32+4*(B+1))<=max_bytes,'instance too large')
    # c[i,m] at first stores coefficients by rightmost point and width.
    c=np.zeros((n+1,K+1),np.int64)
    for ids,v in p.terms.items():
        if len(ids)<=K:
            c[ids[-1]+1,len(ids)]+=v
    c=np.cumsum(c,axis=1)
    for i in range(1,n+1):
        c[i,1:]+=c[i-1,:K]
    path=np.zeros((B+1,n+1,K+1),np.int32)
    # d[i,k] refers to the first i reports.
    d=np.zeros((n+1,K+1),np.int64)
    results={}
    levels=range(1,B+1)
    for level in levels:
        before=d
        d=np.zeros_like(d)
        if unrestricted:
            before=d
        start=0
        for i in range(1,n+1):
            if i-1 in cuts:
                start=i-1
            d[i]=d[i-1]
            for length in range(1,min(K,i-start)+1):
                j=i-length
                prior=j if j in cuts else max(0,j-1)
                candidate=before[prior,:K+1-length]+c[i,length]
                target=d[i,length:]
                pick=candidate>target
                path[level,i,length:][pick]=length
                np.maximum(target,candidate,out=target)
        for b in (['free'] if unrestricted else [b for b in limits if min(b,K)==level]):
            for k in caps:
                i,quota,q=n,k,level
                ids=[]
                while i>0 and q>0:
                    length=int(path[q,i,quota])
                    if length==0:
                        i-=1
                        continue
                    i-=length
                    ids.extend(range(i,i+length))
                    quota-=length
                    if i not in cuts:
                        i-=1
                    if not unrestricted:
                        q-=1
                ids=tuple(sorted(ids))
                value=p.gain-int(d[n,k])
                need(len(ids)<=k and (unrestricted or runs(ids,cuts)<=b)
                     and value==p.value(ids),'run replay')
                results[k,b]=value,ids
    if not unrestricted:
        results.update({(k,b):(p.gain,()) for k in caps for b in limits if min(b,K)==0})
    return results


def minimize(p,caps,limits=(1,2,3,4),cuts=()):
    if disconnected(p,max(caps),cuts):
        return constrained(p,caps,limits,cuts)
    return intervals(p,caps,limits,cuts)
