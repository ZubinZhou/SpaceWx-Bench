"""Lower bounds for a fixed intact orientation. Integer ticks. Does not read exact scores."""
from collections import defaultdict
from types import SimpleNamespace
import numpy as np

def group_days(units):
    groups = defaultdict(list)
    for u in units:
        groups[u.label[:10]].append(u)
    for day, group in groups.items():
        keys = sorted(set().union(*(set(u.keys) for u in group)))
        assert len(keys) <= 16
        mask = np.arange(1 << len(keys))
        values = np.zeros((len(mask), group[0].v.shape[1]), dtype=np.int64)
        for u in group:
            sub = sum(((mask >> keys.index(k)) & 1) << j for j,k in enumerate(u.keys))
            values += u.v[sub]
        yield SimpleNamespace(keys=keys, v=values, label=day)

def span(t, units, ab):
    # Overcharge holes, cuts and events touched by both blocks.
    n,k,m = t.n,t.cap,len(ab[0])
    left = np.zeros((n+1,m),int); right = left.copy()
    full = np.zeros(m,int)
    for u in units:
        gap = u.v[:,ab[0]]-u.v[:,ab[1]]
        w = gap[0]-gap.min(0)
        full += gap[0]
        if w.any():
            left[u.keys[0]+1] += w
            right[u.keys[-1]+1] += w
    left,right = left.cumsum(0),right.cumsum(0)
    dp = np.zeros((k+1,n+1,m),int)
    for _ in range(2):
        prev,dp = dp,dp.copy()
        for size in range(1,k+1):
            x = dp[size:,size:]
            np.maximum(x,prev[:-size,:-size]+left[size:]-right[:-size],out=x)
        np.maximum.accumulate(dp,axis=1,out=dp)
    return full-dp[:,-1]

def segments(t, units, ab):
    """Single-run damage plus an upper bound on within-unit two-run interactions.
    i = last missing index of left run, j = first of right. For far runs
    all interactions vanish. Near runs retain i,j but relax local lengths.
    """
    n,k,m = t.n,t.cap,len(ab[0])
    width = max([0]+[u.keys[-1]-u.keys[0] for u in units if u.keys])
    # start, length, service. Only starts within k-1 of a key can affect it.
    loss = np.zeros((n,k+1,len(t.names)),np.int64)
    full = np.zeros(len(t.names),np.int64)
    correction = np.zeros((width+1,n,m),np.int64)
    sizes = np.arange(k+1)
    for u in units:
        full += u.v[0]
        if not u.keys or not np.any(u.v[0]!=u.v):
            continue
        l,r = u.keys[0],u.keys[-1]
        a = max(0,l-k+1)
        starts = np.arange(a,r+1)[:,None]
        masks = sum((((starts<=p)&(p<starts+sizes)).astype(int))<<b
                    for b,p in enumerate(u.keys))
        v = u.v[0]-u.v
        loss[a:r+1] += v[masks]
        for i in range(l,r):
            left = {sum(1<<b for b,p in enumerate(u.keys) if s<=p<=i)
                    for s in range(l,i+1)}
            for j in range(i+1,r+1):
                if j==i+1 and j not in t.cuts:
                    continue
                right = {sum(1<<b for b,p in enumerate(u.keys) if j<=p<=e)
                         for e in range(j,r+1)}
                # Independent local lengths, including zero interaction.
                delta = np.array([v[x|y]-v[x]-v[y] for x in left for y in right])
                correction[j-i,i] += np.maximum(0,(delta[:,ab[0]]-delta[:,ab[1]]).max(0))
    start = loss[:,:,ab[0]]-loss[:,:,ab[1]]
    # No fictitious adjacency across a clock break inside a single run.
    neg = -10**12
    end = np.full_like(start,neg)
    part = np.cumsum(np.isin(np.arange(n),t.cuts))
    start[:,0] = neg
    for h in range(1,k+1):
        valid = (part[:n-h+1]==part[h-1:])
        start[:n-h+1,h][~valid] = neg
        start[n-h+1:,h] = neg
        end[h-1:,h] = start[:n-h+1,h]
    worst = np.maximum(0,start.max((0,1)))
    # Both nonempty. At most k in total.
    before = np.maximum.accumulate(end,axis=1)
    far = np.maximum.accumulate(before,axis=0)
    if width+1<n:
        far_gap = width+1
        # With width=0 allow adjacent segments as a relaxation.
        worst = np.maximum(worst,(far[:-far_gap]+start[far_gap:,::-1]).max((0,1)))
    for gap in range(1,width+1):
        bound = (before[:-gap]+start[gap:,::-1]).max(1)+correction[gap,:-gap]
        if gap==1:
            bound[~np.isin(np.arange(1,n),t.cuts)] = neg
        worst = np.maximum(worst,bound.max(0))
    return full[ab[0]]-full[ab[1]]-worst
