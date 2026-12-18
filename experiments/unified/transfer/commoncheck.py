from protocol import *
from reverse import back
from collections import defaultdict
assert hashlib.sha256(Path("P1.md").read_bytes()).hexdigest()=="973277befc27c56caf0822c7b0ff3e6f0391486b9a39e3111483e04d96083d02"
O=Path("out")
def write(name,rows):
 if not rows:return
 with (O/(name+".csv")).open("w",encoding="utf8",newline="") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def flag(a,b):return int(a>0)-int(b<0)
def verify(t,units,play,metric,meta,full=True):
 m=len(t.names);D,b=raw(t,units,m)
 assert np.array_equal(play(())[metric],b)
 if full:
  v=back(t,units,2,t.cap).min((0,1));r=v[2*m:].reshape(m,m)
 def opt(x,base,fn):
  a,mask=solve(t,x,t.cap,2);p=play(mask)
  assert a+base==fn(p[metric])
  return int(base+a),mask
 L=[];U=[]
 for i in range(m):
  l,_=opt(D[:,:,i],b[i],lambda z:z[i])
  u,_=opt(-D[:,:,i],-b[i],lambda z:-z[i])
  L.append(l);U.append(-u)
  if full:assert l==v[i] and u==v[m+i]
 result=[]
 for i,j in pairs(range(m),2):
  x=D[:,:,i]-D[:,:,j];y=b[i]-b[j]
  a,ma=opt(x,y,lambda z:z[i]-z[j]);c,mc=opt(-x,-y,lambda z:z[j]-z[i])
  if full:assert a==r[i,j] and c==r[j,i]
  assert L[i]-U[j]<=a<=y<=-c<=U[i]-L[j]
  result.append(dict(**meta,metric=metric,a=t.names[i],b=t.names[j],intact=y,solo_low=L[i]-U[j],solo_high=U[i]-L[j],low=a,high=-c,strict=flag(a,-c),min_ids=ids(ma),max_ids=ids(mc)))
 return result
def summary(t,z,meta):
 def keep(key):
  dead=set()
  for r in z:
   if r[key+'low']>0:dead.add(r['b'])
   if r[key+'high']<0:dead.add(r['a'])
  return ' '.join(a for a in t.names if a not in dead)
 return dict(**meta,metric=z[0]['metric'],N=t.n,K=t.cap,solo=sum(int(r['solo_low']>0 or r['solo_high']<0) for r in z),strict=sum(abs(r['strict']) for r in z),reversible=sum(int(r['low']<0<r['high']) for r in z),independent=keep('solo_'),shared=keep(''))
def loadrows(f):
 with open(f,encoding="utf8",newline="") as g:return list(csv.DictReader(g))
