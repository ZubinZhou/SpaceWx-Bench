from protocol import *
def add(t,k,play,out,solos):
 m=len(t.names);D,base=raw(t,t.metrics[k],m)
 assert np.array_equal(play(())[k],base)
 leads=[]
 if t.task=='D6':
  for lead in [21,45,69]:
   units=[u for u in t.units if u.lead==lead]
   assert len(units)==981
   leads.append(raw(t,units,m))
 for pct,K,R in jobs(t):
  stamp=dict(**header(t),metric=k,pct=pct,files=K,runs='archive' if R<0 else R or 'free',den=t.den)
  if R<0:arr=np.stack([play(mask)[k] for mask in t.archive])
  def one(i,j):
   f=D[:,:,i]-(D[:,:,j] if j!=None else 0) if i!=None else -D[:,:,j]
   score=lambda z:(z[...,i] if i!=None else 0)-(z[...,j] if j!=None else 0)
   if R<0:
    v=score(arr);ix=v.argmin();v,mask=v[ix],t.archive[ix]
   else:
    v,mask=solve(t,f,K,R)
    v+=score(base)
   assert v==score(play(mask)[k]),(stamp,i,j,v,score(play(mask)[k]))
   return int(v),ids(mask)
  lo=[];hi=[]
  for i,n in enumerate(t.names):
   l,a=one(i,None);u,b=one(None,i)
   lo.append(l);hi.append(-u)
   solos.append(dict(**stamp,model=n,intact=base[i],minimum=l,maximum=-u,min_ids=a,max_ids=b))
  def step(i,j):
   return sum(solve(t,d[:,:,i]-d[:,:,j],K,R)[0]+v[i]-v[j] for d,v in leads)
  for i,j in pairs(range(m),2):
   l,a=one(i,j);u,b=one(j,i);u=-u
   sep=lo[i]-hi[j];high=hi[i]-lo[j]
   assert sep<=l<=base[i]-base[j]<=u<=high
   if leads:
    ll,lh=step(i,j),-step(j,i)
    assert ll<=l and lh>=u
   else:ll=lh=''
   out.append(dict(**stamp,a=t.names[i],b=t.names[j],intact=base[i]-base[j],solo_low=sep,solo_high=high,low=l,high=u,min_ids=a,max_ids=b,lead_low=ll,lead_high=lh))
def main(dest):
 dest.mkdir()
 tests,stats,cov,files=setup()
 for name,v in [('alarm',stats),('coverage',cov),('files',files)]:save(dest/(name+'.csv'),v)
 rows=[];solos=[];base=[]
 for t in tests:
  play=replay(t);z=play(())
  for i,n in enumerate(t.names):
   if t.task!='D6':
    a,=[x for x in stats if (x['task'],x['period'],x['protocol'],x['model'])==(t.task,t.period,t.mode,n)]
    assert z['F'][i]==a['false']
   base.append(dict(**header(t),model=n,files=t.n,calls=t.ncalls,uncovered=t.nuncovered,targets=t.nt,verified=t.nobs,negative=t.nneg,units=len(t.units),hits=z['H'][i] if 'H'in z else '',false=z['F'][i] if 'F'in z else '',utility=z['U'][i] if 'U'in z else '',mae=-z['negMAE'][i]/t.den if 'negMAE'in z else ''))
  for k in t.metrics:
   add(t,k,play,rows,solos)
   print(t.task,t.period,t.rule,k,len(rows),play.cache_info(),flush=True)
 for name,v in [('intact',base),('pairs',rows),('services',solos)]:save(dest/(name+'.csv'),v)
if __name__=='__main__':main(Path(sys.argv[1]))
