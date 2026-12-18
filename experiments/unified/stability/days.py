from grid import *
import interface
def run():
 old=flare.source
 rows=[];tot=[];actions={}
 ref={(x['period'],x['a'],x['b']):x for x in read(ex/'unified/matrix/out/pairs.csv') if x['task']=='D5' and x['metric']=='H' and x['pct']=='5' and x['runs']=='2' and x['protocol']=='original'}
 for variant in ['published','full','matched','entrant']:
  d=old()
  if variant!='published':
   zz=np.load('refit.npz')[variant]
   queries=list(flare.queries(d));assert len(queries)==len(zz)
   for (r,p),v in zip(queries,zz):
    if variant=='full':assert np.abs(p[1:]-v).max()<1.e-5
    p[1:]=v.tolist()
  flare.source=lambda:d
  for t in tasks.days():
   t.st=flare.Daily(t.period,d['panels'][t.period],t.names,np.array(t.q))
   play=replay(t);z=play(())
   neg=[];allx=[]
   for date,day in d['panels'][t.period].items():
    if day['y']==None:continue
    keys=[t.files.index(k) for _,k in flare.day_links(day)]
    v=np.array([(flare.options(day,{t.files[k] for bit,k in enumerate(keys) if mask>>bit&1},4)>t.q).any(0) for mask in range(1<<len(keys))],dtype='i8')
    allx.extend(v)
    if not day['y']:neg.append(tasks.unit(keys,-v,date))
   acts=np.array(allx);actions[variant,t.period]=acts
   for i,n in enumerate(t.names):
    tot.append(dict(variant=variant,year=t.period,name=n,q=t.q[i],H=z['H'][i],F=z['F'][i],day_states=len(acts),changed=(acts[:,i]!=actions['published',t.period][:,i]).sum(),mask_only=(acts[:,i]!=actions['matched',t.period][:,i]).sum() if variant=='entrant' else ''))
   for metric,units in [('H',t.units),('minusF',neg)]:
    D,b=raw(t,units,4)
    assert np.array_equal(b,z[metric])
    def one(i,j):
     v,mask=solve(t,D[:,:,i]-D[:,:,j],t.cap,2)
     w=play(mask)[metric];assert v+b[i]-b[j]==w[i]-w[j]
     return w[i]-w[j],ids(mask)
    for i,j in pairs(range(4),2):
     l,x=one(i,j);u,y=one(j,i)
     r=dict(variant=variant,year=t.period,a=t.names[i],b=t.names[j],metric=metric,intact=b[i]-b[j],low=l,high=-u,margin=dist(l,-u),min_ids=x,max_ids=y)
     if variant=='published' and metric=='H':assert all(r[k]==int(ref[t.period,r['a'],r['b']][k]) for k in ['low','high','intact'])
     rows.append(r)
 flare.source=old
 save(out/'d5_pairs.csv',rows);save(out/'d5_scores.csv',tot)
if __name__=='__main__':run()
