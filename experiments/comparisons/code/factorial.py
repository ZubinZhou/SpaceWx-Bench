from base_exp import *
from prepare import get,panels,ridge
from compare import clusters,PROB,SCALAR
from dataclasses import replace
models=['ridge_min','tree_min','ridge_full','tree_full']
def cols(task,x):
 if task in ['D1','D2']:return np.arange(0,x.shape[1],x.shape[1]//24)
 if task=='D3':return np.arange(18,24)
 return np.array({'D4':[0,4],'D5':[0,4],'D6':[0,2,3,4],'KP':[0,2]}[task])

def rfit(k,s,tag):
 ix=cols(k,s.train.x) if tag=='min' else np.arange(s.train.x.shape[1])
 def subset(q):return replace(q,x=q.x[:,ix],columns=tuple(q.columns[i] for i in ix))
 a,v,t=map(subset,[s.train,s.val,s.test])
 cand=[]
 for alpha in [.001,.1,1.]:
  fn=ridge(a,alpha,k in PROB)
  val=v.weight@(abs(fn(v)-v.y)**(1 if k=='D6' else 2))
  cand.append((val,alpha,fn))
 value,alpha,model=min(cand)
 return model(v),np.maximum(0,model(t)) if k=='D6' else model(t),alpha,value,model
def metric(k,err,group,draw=None):
 size=np.bincount(group)
 sums=np.column_stack([np.bincount(group,weights=x) for x in err.T])
 if k=='D3':
  sums=sums/np.maximum(size[:,None],1);size=(size>0).astype(int)
 if draw is None:out=sums.sum(0)/size.sum()
 else:
  denom=draw[:,:len(size)]@size
  out=(draw[:,:len(size)]@sums)/np.where(denom[:,None]>0,denom[:,None],np.nan)
 return np.sqrt(out) if k in SCALAR else out
def contrasts(v):
 a,b,c,d=v.T
 return dict(info_ridge=a-c,info_tree=b-d,model_min=a-b,model_full=c-d,interaction=(b-d)-(a-c))

if __name__=='__main__':
 from fit import trees
 for k in ['D1','D2','D3','D4','D5','D6','KP']:
  if len(sys.argv)>1 and k not in sys.argv[1:]:continue
  ds,splits=get(k)
  for split in splits:
   a,v,t=split.train,split.val,split.test
   assert t.y is None and max(a.target)<min(v.issue) and max(v.target)<min(t.issue)
   pred=[]
   for tag in ['min','full']:
    ids=cols(k,a.x) if tag=='min' else np.arange(a.x.shape[1])
    pred.append(rfit(k,split,tag)[1])
    pred.append(trees(a.x[:,ids],a.y,a.weight,v.x[:,ids],v.y,v.weight,t.x[:,ids],k)[0])
   np.savez(local/(k+'_'+split.fold+'_score.npz'),test=np.column_stack(pred))
