from decision import *
def main():
 v,a,b=panels();q=calibrate(v,'joint');rows=read(out/'rosters.csv');backup=read(out/'backup.csv')
 discrepancies=[];n=0
 for d in (a,b):
  y=d.target[0][:4]
  plan=json.loads((out/('lock'+y+'.json')).read_bytes())
  for block in dict.fromkeys(r['block'] for r in rows if r['year']==y):
   sel=[r for r in rows if r['year']==y and r['block']==block]
   z=window(d,sel[0]['first'],sel[0]['last']+'Z')
   t,u,play=build(z,q);_,other,p2=build(z,q,False)
   L=back(t,u['U'],2,t.cap).min((0,1));M=L[22:].reshape(11,11)
   alt=back(t,other['U'],2,t.cap).min((0,1))
   mix=copy(t);mix.names=t.names*2
   both=[Obj(keys=w.keys,v=np.pad(w.v,((0,0),pad))) for g,pad in [(u['U'],(0,11)),(other['U'],(11,0))] for w in g]
   dif=back(mix,both,2,t.cap).min((0,1))[44:].reshape(22,22)
   for j,r in enumerate([x for x in backup if x['year']==y and x['block']==block]):
    assert r['name']==t.names[j]
    assert [int(r[k]) for k in ['chain','direct','delta_low','delta_high']]==[L[j],alt[j],dif[11+j,j],-dif[j,11+j]]
   proofs=set();probs=compile_scores(t,u['U'])
   for r in sel:
    sub=[t.names.index(k) for k in r['members'].split()];p=int(r['pool']);v=int(r['worst'])
    assert r['members'].split()==next(x['members'] for x in plan['lists'] if x['pool']==p and x['policy']==r['method'])
    assert int(r['single_worst'])==-M[t.names.index(r['single']),:p].min()
    upper=(-M[sub,:p]).min(0)
    def loss(x):return x[:p].max()-x[sub].max()
    mask=tuple(map(int,r['ids'].split()))
    assert loss(play(mask)['U'])==v==48*int(r['deltaH'])-int(r['deltaF'])
    assert v<=max(0,upper.max())
    for i in np.flatnonzero(upper>v):
     problem=(int(i),tuple(sub),v)
     if problem not in proofs:
      print('joint proof',y,block,problem,flush=True)
      answer,witness=rs.joint(t,probs,t.names[i],[t.names[j] for j in sub],v)
      assert answer==v and witness is None
      proofs.add(problem)
     discrepancies.append((y,block,int(i),tuple(sub),v,int(upper[i])))
    n+=1
   print(y,block,n,len(discrepancies),flush=True)
 assert n==72;print('Verified',n,'policies and',len(set(discrepancies)),'joint certificates')
if __name__=='__main__':main()
