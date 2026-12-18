from protocol import *
out=Path("out");out.mkdir(exist_ok=True)
def dist(lo,hi):return lo if lo>0 else hi if hi<0 else 0
def kp():
 return [t for t in setup()[0] if t.rule=='joint5']
def grid():
 prev={(x['period'],x['protocol'],x['metric'],x['runs'],x['a'],x['b']):x for x in read(ex/'unified/matrix/out/pairs.csv') if x['protocol'].startswith('joint5') and x['pct']=='5' and x['runs'] in ('2','4','free')}
 data=[];jack=[];verified=0
 for t in kp():
  m=len(t.names);assert m==11
  neg=scoring(t,True)[1]
  for join,first in it.product([0,7],[False,True]):
   a=rs.alerts(t,np.array(t.q),join,first)
   play=replay(a)
   for cost in [0,48,24,96]:
    units=a.units if not cost else [Obj(keys=u.keys,label=u.label,v=u.v*cost) for u in a.units]+neg
    D,b=raw(a,units,m)
    def calc(mask):
     z=play(mask)
     return z['H'] if not cost else cost*z['H']-z['F']
    assert np.array_equal(calc(()),b)
    for r in [2,4,0]:
     def one(i,j):
      v,mask=solve(a,(D[:,:,i] if i!=None else 0)-(D[:,:,j] if j!=None else 0),a.cap,r)
      def diff(s):return (s[i] if i!=None else 0)-(s[j] if j!=None else 0)
      assert diff(calc(mask))==v+diff(b)
      return v+diff(b),ids(mask),diff(play(mask)['H']),diff(play(mask)['F'])
     lo=[one(i,None)[0] for i in range(m)];hi=[-one(None,i)[0] for i in range(m)]
     for i,j in pairs(range(m),2):
      l,x,h1,f1=one(i,j);u,y,h2,f2=one(j,i);u=-u
      p,q=lo[i]-hi[j],hi[i]-lo[j]
      assert p<=l<=b[i]-b[j]<=u<=q
      row=dict(year=a.period,group=24 if join else 3,credit='first' if first else 'any',runs=r or 'free',cost=cost,a=a.names[i],b=a.names[j],events=len(a.units),intact=b[i]-b[j],low=l,high=u,solo_low=p,solo_high=q,margin=dist(l,u),solo=dist(p,q),min_ids=x,max_ids=y,Hmin=h1,Fmin=f1,Hmax=-h2,Fmax=-f2)
      key=(a.period,'joint5'+('_24h' if join else '')+('_first' if first else ''),'H' if cost==0 else 'U' if cost==48 else '',str(r or 'free'),a.names[i],a.names[j])
      if key in prev:
       assert all(int(prev[key][h])==row[h] for h in ('intact','low','high','solo_low','solo_high')),key
       verified+=1
      data.append(row)

    print(t.period,join,first,cost,D.shape,len(data),verified,flush=True)
  strict=[x for x in data if x['year']==t.period and x['margin'] and x['group']==3 and x['credit']=='any' and x['runs']==2 and not x['cost']]
  gs=t.events.groups;idx=np.array([g[0] for g in gs])
  clusters=np.split(np.arange(len(gs)),np.flatnonzero(idx[1:]-np.array([g[-1] for g in gs[:-1]])>8)+1)
  @functools.lru_cache(10000)
  def hits(mask):return ar.score(t.events,mask,True)[0].astype(int)
  for c in clusters:
   keep=np.setdiff1d(np.arange(len(gs)),c)
   d,b=raw(t,[t.units[k] for k in keep],m)
   for x in strict:
    i,j=[t.names.index(x[h]) for h in ['a','b']]
    if x['margin']<0:i,j=j,i
    v,mask=solve(t,d[:,:,i]-d[:,:,j],t.cap,2)
    z=hits(mask)[keep].sum(0)
    w=v+b[i]-b[j]
    assert w==z[i]-z[j] and abs(w-abs(x['margin']))<=len(c)
    jack.append(dict(year=t.period,a=x['a'],b=x['b'],cluster=t.events.names[c[0]],events=len(c),original=abs(x['margin']),remaining=w,mask=ids(mask)))

  print(t.period,len(clusters),len(jack))
 save(out/'grid.csv',data);save(out/'omit.csv',jack)
 print('checked',verified,len(prev))
 assert verified==len(prev) and len(data)==5280
if __name__=='__main__':grid()
