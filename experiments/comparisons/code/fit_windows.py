from base_exp import *
sys.path[:0]=[str(F),str(F/'lib')]
from fit import trees
result=[]
for r in rd(F/'splits.csv'):
 k=r['task'];key=r['prefix']
 if k not in ('D1','D2'):continue
 q=dict(np.load(F/'private'/(key+'.npz')))
 full=np.load(local/(key+'_score.npz'))['test'][:,2:]
 width=q['x'].shape[1]//24
 out={}
 for tag,first,last in [('recent6',18,24),('recent18',6,24),('delayed18',0,18),('full',0,24)]:
  args={n:(v[:,first*width:last*width] if n in ['x','V','T'] else v) for n,v in q.items() if n not in ['columns','reference']}
  ridge,alpha,cost=reg(*[args[j] for j in ['x','y','w','V','Y','W','T']])
  if tag=='full':
   np.testing.assert_allclose(ridge,full[:,0],atol=1e-7)
   out[tag]=full;continue
  pred,pick,loss,track,_=trees(**args,task=k)
  out[tag]=np.c_[ridge,pred]
  result.append(dict(fold=key,window=tag,alpha=alpha,ridge_val=cost,leaves=pick,tree_val=loss))
 np.savez(local/(key+'.npz'),**out)
 print(key,flush=True)
save('fits',result)
