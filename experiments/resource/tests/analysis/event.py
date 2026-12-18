import sys;sys.path.insert(0,'prev');from prep import *
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.preprocessing import StandardScaler
src=prior/'foundation.py'
sys.argv=['event',str(fit),'weights','eventcache']
exec(src.read_text().split('stats=[]; meta=[]')[0])
from sklearn.metrics import average_precision_score
S=list(load_dataset('D2',fit/'local/D2').splits())
Y=np.array([float(r[-1]) for r in json.loads(Path('prev/D2.json').read_bytes())['dst-grid']])
rows=[];pos=0
def physics(a):
 X=a.x.reshape(len(a.x),24,5)
 dst,V,N,Bz,B=X.transpose(2,0,1)
 E=V*np.maximum(-Bz,0)/1000
 P=V*np.sqrt(np.maximum(N,0))/1000
 return np.column_stack([dst[:,-1],dst[:,-1]-dst[:,-4]]+[np.nanmean(x[:,-n:],1) for n in [1,6,24] for x in [E,P]])
for s in S:
 a,v,b=s.train,s.val,s.test
 y=Y[pos:pos+len(b.x)];pos+=len(y)
 x,r,z=map(physics,[a,v,b])
 mu=np.nanmean(x,0)
 def imp(t):return np.c_[np.where(np.isfinite(t),t,mu),np.isfinite(t)]
 sc=StandardScaler().fit(imp(x))
 def co(t):return sc.transform(imp(t))
 u=Ridge(alpha=.01*len(x)).fit(co(x),a.y)
 pred=u.predict(co(z))
 print(s.fold,'coupling',np.mean((pred-y)**2)**.5)
 D={}
 for q in [v,b]:
  X=q.x.reshape(len(q.x),24,5)[:,:,0]
  D[id(q)]={'recent':X[:,-1]}
 for m in ['bolt','chronos2']:
  X=v.x.reshape(len(v.x),24,5)[:,:,0]
  idx=np.flatnonzero(np.isfinite(X[:,-1]))
  p=np.full(len(X),np.nan)
  for i in range(0,len(idx),64):
   j=idx[i:i+64];p[j]=forecast(m,X[j],26)[:,-1]
  D[id(v)][m]=p
  D[id(b)][m]=np.load('prev/D2.npz')[m].flatten()[pos-len(y):pos]
  np.save(out/(m+s.fold+'.npy'),p)
 for m in ['recent','bolt','chronos2']:
  j=np.isfinite(D[id(v)]['recent']);l=np.isfinite(D[id(b)]['recent'])
  fit1=LogisticRegression(C=1.).fit(D[id(v)][m][j,None]/20,v.y[j]<=-50)
  pp=fit1.predict_proba(D[id(b)][m][l,None]/20)[:,1];truth=y[l]<=-50
  rows.append(dict(year=s.fold,model=m,n=len(pp),events=sum(truth),brier=np.mean((pp-truth)**2),ap=average_precision_score(truth,pp),coupling_rmse=np.mean((pred-y)**2)**.5,nall=len(y)))
  print(rows[-1])
 save('event.csv',rows)
