from kpcheck import *
from inputs import kit
from datetime import datetime
from email.utils import parsedate_to_datetime
assert __debug__ and hashlib.sha256(Path("DECISION.md").read_bytes()).hexdigest()=="60af6697bcaf9a08d988e5376b2712cb41cffde30b85e8b647d43ea9b08c4192"
en=ct.CDLL(str(Path("enumerate.dll").resolve())).enumerate
en.argtypes=[ct.c_int]*5+[ct.c_void_p]*6;en.restype=ct.c_int64
out=Path("out");out.mkdir(exist_ok=True)
def save0(name,rows):
 with (out/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def window(d,l,r):
 e=copy(d);sel=(d.target>=l)&(d.target<r)
 for k in ['target','issue','ids','length','y','kp','p','lead','seed']:setattr(e,k,getattr(d,k)[sel])
 idx=np.unique(e.ids[e.ids>=0]);assert np.all(np.diff(idx)==1)
 e.t=int(sel.sum()//2);e.n=len(idx);e.cap=e.n//20
 e.ids=np.where(e.ids<0,-1,e.ids-idx[0])
 for k in ['slots','files','cuts']:setattr(e,k,getattr(d,k)[idx])
 e.cuts[0]=0
 return e
def count(t):
 # independent count DP over file, amount, runs and last bit
 a=np.zeros((t.cap+1,3,2),dtype='i8');a[0,0,0]=1
 for i in range(t.n):
  z=np.zeros_like(a);z[:,:,0]=a.sum(2);z[1:,1:,1]=a[:-1,:2,0]
  if i in t.cuts:z[1:,1:,1]+=a[:-1,:2,1]
  else:z[1:,:,1]+=a[:-1,:,1]
  a=z
 return a.sum()
def scan(t,D,b,lists):
 m=len(b);assert m==11 and D.flags.c_contiguous and D.dtype==b.dtype==np.int64
 pools=np.array([p for p,sub in lists],dtype='i4')
 flags=np.array([[int(i in sub) for i in range(m)] for p,sub in lists],dtype='i4')
 res=np.zeros((len(lists),5),dtype='i4');cut=gaps(t)
 n=en(t.n,D.shape[1],t.cap,m,len(lists),*[x.ctypes.data for x in (cut,D,b,pools,flags,res)])
 assert n==count(t)
 return n,[(v,tuple(range(a,h))+tuple(range(c,e))) for v,a,h,c,e in res]
def task(d,q):
 t,u,play=build(d,q);_,direct,p2=build(d,q,False)
 D,b=raw(t,u['U'],11);B,b2=raw(t,direct['U'],11)
 assert np.array_equal(b,b2) and np.array_equal(play(())['U'],b) and np.array_equal(b,p2(())['U'])
 assert D.shape[1]>=B.shape[1]
 B=B[:,np.arange(D.shape[1])%B.shape[1],:]
 def one(arr,base,fun):
  v,mask=solve(t,arr,t.cap,2);v+=base
  assert v==fun(play(mask)['U'],p2(mask)['U'])
  return int(v),mask
 vals=[]
 for j in range(11):
  a,x=one(D[:,:,j],b[j],lambda a,c:a[j])
  h,_=one(-D[:,:,j],-b[j],lambda a,c:-a[j])
  l,y=one(B[:,:,j],b[j],lambda a,c:c[j])
  v,z=one(B[:,:,j]-D[:,:,j],0,lambda a,c:c[j]-a[j])
  w,zz=one(D[:,:,j]-B[:,:,j],0,lambda a,c:a[j]-c[j])
  vals.append(dict(name=t.names[j],intact=b[j],chain=a,chain_max=-h,direct=l,delta_low=v,delta_high=-w,min_chain=ids(x),min_direct=ids(y),min_delta=ids(z),max_delta=ids(zz)))
 return Obj(t=t,d=d,u=u,D=D,b=b,play=play,p2=p2,one=one,vals=vals)
def lower(obj):
 t=obj.t;D=obj.D;b=obj.b
 L=np.zeros((11,11),int);masks={}
 for i in range(11):
  for j in range(11):
   if i!=j:L[i,j],masks[i,j]=obj.one(D[:,:,i]-D[:,:,j],b[i]-b[j],lambda a,c:a[i]-a[j])
 v=back(t,obj.u['U'],2,t.cap).min((0,1))
 assert np.array_equal(L,v[22:].reshape(11,11))
 for i,r in enumerate(obj.vals):assert r['chain']==v[i] and r['chain_max']==-v[11+i]
 obj.L=L;obj.masks=masks
 return L
def choose(o,p):
 b=o.b;L=o.L[:p,:p]
 a=np.array([x['chain'] for x in o.vals[:p]]);h=np.array([x['chain_max'] for x in o.vals[:p]])
 win=(a[:,None]>h[None,:]).sum(1)
 members=tuple(map(int,np.where(L.max(0)<=0)[0]));k=len(members)
 def order(j,score):return (-score[j],-b[j],j)
 def first(z):return tuple(sorted(sorted(range(p),key=lambda j:order(j,z))[:k]))
 return dict(shared=members,intact=first(b),floor=first(a),independent=first(win))
def lock(src,q):
 d=src.d;y=d.target[0][:4];n=str(int(y)+1)
 v=view('fixed','valid24') if y=='2024' else view('rolling','year25')
 assert np.array_equal(historical_labels(v),d.kp[:d.t]) and np.array_equal(v.target,d.target[:d.t])
 meta=json.loads(kit().read('experiments/kp/sources.json'))['modified']
 label=parsedate_to_datetime(meta['Kp_def'+y+'.wdc']).isoformat()
 assert label<v.stop==n+'-02-01T00:00:00Z'
 choices=[]
 for p in [11,6]:
  for method,sub in choose(src,p).items():
   j=min(sub,key=lambda i:(-src.b[i],i))
   choices.append(dict(origin=n,source=y,label_time=label,lock=v.stop,pool=p,policy=method,K=len(sub),members=[src.t.names[i] for i in sub],single=src.t.names[j]))
 plan=dict(lists=choices,services=src.vals,use_direct=[r['name'] for r in src.vals if r['direct']>r['chain']],q=q.tolist())
 path=out/('lock'+n+'.json')
 content=json.dumps(plan,default=int,indent=2).encode()
 if path.exists():assert path.read_bytes()==content
 else:path.write_bytes(content)
 print(n,hashlib.sha256(content).hexdigest(),plan['use_direct'],[r['members'] for r in choices],flush=True)
 return json.loads(path.read_bytes())
def evaluate(o,plan,block,lost,rows,rescue,cal):
 d=o.d;t=o.t;y=d.target[0][:4];names=t.names
 assert min(d.issue)>=plan['lists'][0]['lock']
 gap=tuple(i for i,k in enumerate(t.files) if k in lost)
 tag=dict(year=y,block=block)
 for i,f in enumerate(t.files):cal.append(dict(**tag,id=i,file=f,slot=d.slots[i],gap=int(i in gap),cut=int(i in t.cuts)))
 lists=[(r['pool'],tuple(names.index(k) for k in r['members'])) for r in plan['lists']]
 total,answers=scan(t,o.D,o.b,lists)
 full=o.play(());obs=o.play(gap)
 for r,(p,sub),(v,mask) in zip(plan['lists'],lists,answers):
  assert len(mask)<=t.cap and len(kp_stress.shape(mask,t))<=2
  def loss(a):return max(a[:p])-max(a[i] for i in sub)
  z=o.play(mask)
  assert v==loss(z['U']) and v>=loss(o.b)
  j=names.index(r['single'])
  # Exact regret of a fixed single service, upper bound for hindsight switching
  upper={};w={}
  for h in sub:
   vals=[(0,())]
   for i in range(p):
    if i!=h:vals.append(o.one(o.D[:,:,h]-o.D[:,:,i],o.b[h]-o.b[i],lambda a,c:a[h]-a[i]))
   low,mm=min(vals);upper[h]=-low;w[h]=mm
  assert v<=min(upper.values())
  assert upper[j]==max(o.play(w[j])['U'][:p])-o.play(w[j])['U'][j]
  top=max(range(p),key=lambda i:z['U'][i]);best=max(sub,key=lambda i:z['U'][i])
  rows.append(dict(**tag,pool=p,method=r['policy'],K=len(sub),members=' '.join(r['members']),single=r['single'],first=d.target[0],last=d.target[d.t-1],events=len(t.units),files=t.n,cap=t.cap,masks=total,archive_n=len(gap),archive_runs=len(kp_stress.shape(gap,t)),intact=loss(o.b),archive=loss(obs['U']),worst=v,ids=ids(mask),winner=names[top],retained=names[best],deltaH=z['H'][top]-z['H'][best],deltaF=z['F'][top]-z['F'][best],single_intact=max(o.b[:p])-o.b[j],single_archive=max(obs['U'][:p])-obs['U'][j],single_worst=upper[j],single_ids=ids(w[j])))
 both=o.p2(gap)
 for i,r in enumerate(o.vals):
  direct=r['name'] in plan['use_direct']
  rescue.append(dict(**tag,**r,selected='direct' if direct else 'chain',floor_change=(r['direct']-r['chain']) if direct else 0,archive_chain=obs['U'][i],archive_direct=both['U'][i],dH=both['H'][i]-obs['H'][i],dF=both['F'][i]-obs['F'][i]))
 print(y,block,total,[x['worst'] for x in rows[-8:]],flush=True)
def main():
 v,a,b=panels();q=tasks.joint_cut(v,5)
 assert np.array_equal(q,calibrate(v,'joint'))
 A=task(v,q);lower(A);plan=lock(A,q)
 rows=[];rescue=[];cal=[]
 for d in [a,b]:
  y=d.target[0][:4];o=task(d,q);ix,gs=ar.calendar(o.t,y[2:]);lost={o.t.files[ix[k]] for k in gs}
  if y=='2026':o=task(window(d,'2026-02-03','2026-10'),q)
  L=lower(o)
  if y=='2025':
   x=[r for r in read(ex/'unified/matrix/out/pairs.csv') if r['protocol']=='joint5' and r['metric']=='U' and r['period']==y and r['runs']=='2' and r['pct']=='5']
   assert len(x)==55
  else:
   x=[r for r in read(ex/'unified/transfer/out/hist_pairs.csv') if r['panel']=='fixed26' and r['metric']=='U' and r['rule']=='joint']
   assert len(x)==15
  for r in x:
   i,j=[o.t.names.index(r[k]) for k in ('a','b')]
   assert (int(r['low']),int(r['high']))==(L[i,j],-L[j,i])
  assert min(o.d.issue)>=plan['lists'][0]['lock']
  evaluate(o,plan,'full',lost,rows,rescue,cal)
  for l,r in [('02','05'),('05','08'),('08','10'),('10','13')]:
   if l=='10' and y=='2026':continue
   z=task(window(o.d,y+'-'+l,y+'-'+r),q)
   evaluate(z,plan,l,lost,rows,rescue,cal)
  if y=='2025':plan=lock(o,q)
 save0('rosters',rows);save0('backup',rescue);save0('calendar',cal)
if __name__=='__main__':main()
