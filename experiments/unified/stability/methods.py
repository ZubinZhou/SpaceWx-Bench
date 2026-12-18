from protocol import *
sys.path.insert(0,str(ex/'certify/shared'))
import local_bounds as lb
import math
def memory():
 c=ct.c_size_t
 class mem(ct.Structure):_fields_=[('length',ct.c_uint32),('faults',ct.c_uint32),('peak',c),('ws',c),('other',c*6)]
 r=mem();r.length=ct.sizeof(r)
 assert ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1),ct.byref(r),r.length)
 return round(r.peak/1048576,2)
def filebound(t,u,i,j,R):
 den=math.lcm(*range(1,1+max(len(a.keys) for a in u)))
 damage=np.zeros(t.n,dtype='i8')
 base=local=0
 for a in u:
  z=a.v[:,i]-a.v[:,j];base+=z[0];local+=z.min()
  if z.min()==z[0]:continue
  w=[0]*len(a.keys)
  for mask,v in enumerate(z):
   if v>=z[0]:continue
   part=int(z[0]-v)*den//mask.bit_count()
   for h in range(len(a.keys)):
    if mask>>h&1:w[h]=max(w[h],part)
  for h,k in enumerate(a.keys):damage[k]+=w[h]
 v,_=solve(t,-np.repeat(damage[:,None],2,axis=1),t.cap,R)
 return max(local,base-((-v)//den))
def run():
 tests,*_=setup()
 truth=read(ex/'unified/matrix/out/pairs.csv');old=read(ex/'certify/shared/methods.csv')
 samples=[];results=[];costs=[]
 for t in tests:
  if t.rule!='joint5':continue
  m=11 if t.task=='KP' else 4
  for k,units in t.metrics.items():
   if k=='minusF':continue
   tt=timer();D,base=raw(t,units,m);prep=timer()-tt
   n,S,_=D.shape;gap=gaps(t)
   I,J=map(np.array,zip(*pairs(range(m),2)))
   play=replay(t)
   for pct,K,R in jobs(t):
    if pct!=5 or R==9:continue
    stamp=dict(task=t.task,period=t.period,metric=k,runs=R or 'free',den=t.den)
    group=[x for x in truth if x['protocol']=='joint5' and x['pct']=='5' and all(x[col]==str(v) for col,v in stamp.items()) and x['a'] in t.names[:m] and x['b'] in t.names[:m]]
    assert [(r['a'],r['b']) for r in group]==[(t.names[i],t.names[j]) for i,j in zip(I,J)]
    lo,hi=[np.array([int(x[h])for x in group])for h in ['low','high']]
    reverse=(lo<0)&(hi>0)
    exact=[];greed=[]
    for method,buffer in [('minimum',exact),('greedy',greed)]:
     tt=timer()
     for i,j in zip(I,J):
      for l,h in [(i,j),(j,i)]:
       val,mask=solve(t,D[:,:,l]-D[:,:,h],K,R,method)
       buffer.append((val+base[l]-base[h],mask,l,h))
     costs.append(dict(**stamp,method=method,seed='',seconds=timer()-tt,setup_s=prep,peak_process_MiB=memory()))
     for val,mask,i,j in buffer:
      v=play(mask)[k]
      assert val==v[i]-v[j]
    tt=timer()
    if R==2:
     both=(np.r_[I,J],np.r_[J,I])
     sg=lb.segments(t,units,both);sp=lb.span(t,units,both)[-1]
     costs.append(dict(**stamp,method='segment_span',seed='',seconds=timer()-tt,setup_s=prep,peak_process_MiB=memory()))
     tt=timer()
    for p,(x,i,j) in enumerate(zip(group,I,J)):
     gl=greed[2*p][0];gh=-greed[2*p+1][0]
     assert lo[p]==exact[2*p][0]<=gl<=gh<=-exact[2*p+1][0]==hi[p]
     fl=filebound(t,units,i,j,R);fh=-filebound(t,units,j,i,R)
     assert fl<=lo[p] and fh>=hi[p]
     L=max(fl,int(x['solo_low']));H=min(fh,int(x['solo_high']))
     if k=='negMAE':L=max(L,int(x['lead_low']));H=min(H,int(x['lead_high']))
     orig=(L,H);seg='';span=''
     su=pu=''
     if R==2:
      seg=sg[p];su=-sg[p+len(I)];span=sp[p];pu=-sp[p+len(I)]
      L=max(L,seg,span);H=min(H,su,pu)
     assert L<=lo[p] and H>=hi[p]
     results.append(dict(**stamp,a=x['a'],b=x['b'],low=lo[p],high=hi[p],greedy_low=gl,greedy_high=gh,greedy_min=ids(greed[2*p][1]),greedy_max=ids(greed[2*p+1][1]),file_low=fl,file_high=fh,basic_low=orig[0],basic_high=orig[1],span_low=span,span_high=pu,segment_low=seg,segment_high=su,ind_low=x["solo_low"],ind_high=x["solo_high"],bound_low=L,bound_high=H))
    costs.append(dict(**stamp,method='file_local',seed='',seconds=timer()-tt,setup_s=prep,peak_process_MiB=memory()))
    for seed in range(20261218,20261238):
     prev=None
     for B in [100,1000,10000]:
      tt=timer()
      y=np.zeros((B+1,m),dtype='i8')
      assert lib.sample(n,S,K,R,gap.ctypes.data,D.ctypes.data,m,seed,B,y.ctypes.data)==0
      y+=base
      a=y[:,I]-y[:,J];l,h=a.min(0),a.max(0)
      dur=timer()-tt
      if prev is not None:assert np.array_equal(y[:len(prev)-1],prev[:-1])
      prev=y
      assert np.all(lo<=l) and np.all(hi>=h)
      costs.append(dict(**stamp,method='sample'+str(B),seed=seed,seconds=dur,setup_s=prep,peak_process_MiB=memory()))
      for x,u,v in zip(group,l,h):
       samples.append(dict(**stamp,a=x['a'],b=x['b'],seed=seed,B=B,sample_low=u,sample_high=v))
    print(stamp,len(samples),memory(),flush=True)
 for name,table in [('samples',samples),('methods',results),('timing',costs)]:save('out/'+name+'.csv',table)
if __name__=='__main__':run()
