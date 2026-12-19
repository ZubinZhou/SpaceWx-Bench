from pathlib import Path as P
import csv,sys,os,math,json,hashlib,time,subprocess
import numpy as np
here=P(__file__).resolve().parent
repo=P(os.environ['REP']).resolve()
ex=repo/'experiments'
out=here/'results'
out.mkdir(exist_ok=True)
def read(f):
 with P(f).open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
def save(name,rows):
 with (out/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
  w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def equal(a,b,tol=1e-9):np.testing.assert_allclose(a,b,atol=tol,rtol=0)
def inputs(task):
 sys.path[:0]=[str(repo),str(ex/'neural')]
 from compare import panels,load_dataset
 ds=load_dataset(task,P(os.environ['FD'])/'local'/task if task in ['D1','D2','D3'] else None)
 parts=list(ds.splits())
 for s in parts:
  assert max(s.train.target)<min(s.val.issue) and max(s.val.target)<min(s.test.issue) and s.test.y is None
 return ds,parts,panels(task,ds,parts)
def block(d,e,span,seed,B=20000):
 dates=np.array(d,dtype='U10').astype('datetime64[D]');y=dates.astype('datetime64[Y]')
 key,ix=np.unique(y.astype(int)*400+(dates-y.astype('datetime64[D]')).astype(int)//span,return_inverse=True)
 ix=ix.ravel(); n=np.bincount(ix);sums=np.stack([np.bincount(ix,weights=a) for a in e.T],axis=1)
 yr=key//400
 w=np.zeros((B,len(key)));rng=np.random.default_rng(seed)
 for y in np.unique(yr):
  k=np.flatnonzero(yr==y)
  w[:,k]=rng.multinomial(len(k),np.full(len(k),1/len(k)),size=B)
 equal(sums.sum(0)/n.sum(),e.mean(0),1e-7)
 return e.mean(0),w@sums/(w@n)[:,None],yr,n,sums
def inference(obs,s):
 z=s-s.mean();l,u=np.quantile(z,[.025,.975]);a,b=np.quantile(s,[.025,.975])
 pv=min(1.,2*(1+min(sum(z<=obs),sum(z>=obs)))/(1+len(z)))
 return dict(contrast=obs,lo=obs-u,hi=obs-l,p=pv,percentile_lo=a,percentile_hi=b,se=s.std(ddof=1))

