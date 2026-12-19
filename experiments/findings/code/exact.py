from links import *
import ctypes as ct,csv
dll=ct.CDLL(str((Path('../archive/engine.dll')).resolve()))
fun=dll.minimum;fun.argtypes=[ct.c_int]*4+[ct.c_void_p]*3;fun.restype=ct.c_int64
gap=np.zeros(n,'i4');gap[t.cuts]=1
def solve(D):
 out=np.zeros(n,'i4');x=np.ascontiguousarray(D,'i8')
 z=fun(n,8,49,2,gap.ctypes.data,x.ctypes.data,out.ctypes.data)
 ids=np.flatnonzero(out)
 assert z<=0 and len(ids)<=49 and sum(v==0 or not out[v-1] or gap[v] for v in ids)<=2
 return z,tuple(map(int,ids))
A=np.zeros((n,8,L),np.int64)
B=np.zeros_like(A)
for u,v,r in zip(a,b,loss):
 A[u]+=r[:,2]-r[:,0]
 if v>=0:
  assert 1<=u-v<=3
  B[v]+=r[:,1]-r[:,0]
  B[u,(np.arange(8)&(1<<(u-v-1)))!=0]-=r[:,1]-r[:,0]
result=[]
for l,r in zip(i,j):
 item=dict(a=names[l],b=names[r])
 for label,D,init in [('row',A,base[r]-base[l]),('linked',A+B,base[r]-base[l]),('bias',B,0)]:
  for tag,sign in [('lo',1),('hi',-1)]:
   dz,mask=solve(sign*(D[:,:,r]-D[:,:,l]))
   value=init+sign*dz
   raw,_,full,bad=direct(mask)
   ref=t.direct(mask)
   assert all(-full[u]==ref[name][0] for u,name in enumerate(names))
   target={'row':raw,'linked':full,'bias':full-raw}[label]
   assert value==target[r]-target[l]
   item[label+'_'+tag]=value/den
   item[label+'_'+tag+'_ids']=' '.join(map(str,mask))
   if label=='linked':
    q,=[v for v in tab if set([v['a'],v['b']])==set([names[l],names[r]])]
    same=q['a']==names[l]
    assert value==(1 if same else -1)*int(q['low' if (tag=='lo')==same else 'high'])
  item[label+'_order']=int(item[label+'_lo']>0)-int(item[label+'_hi']<0)
 result.append(item)
with open('exact.csv','w',newline='') as f:
 w=csv.DictWriter(f,list(result[0]));w.writeheader();w.writerows(result)
print('strict',sum(abs(r['row_order']) for r in result),sum(abs(r['linked_order']) for r in result),'different',[(r['a'],r['b']) for r in result if r['row_order']!=r['linked_order']])
