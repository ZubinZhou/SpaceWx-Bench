"""Exploratory contrasts selected using observed scores. These are NOT confirmatory comparisons."""
from p0common import *
from load_primary import fetch,dataset
from resolution import draws,mde
from types import SimpleNamespace
import io
def saved():
    hashes={
        'D1deep.npz':'7615533f688feb8c1889a23c6acd3ea637ba57611ba023e1926e118799a23247',
        'D2deep.npz':'585f5916ab34098eb1c1ba81f2a07ef1b99e99a02a805d3e9bd62344f2874aec',
        'prev/D3.npz':'8590e406b5881ca633833bad49dcd68bfdf0a3ead367ed62abede0b440e2444a',
        'prev/D4.npz':'d68c9a1de82b9e7c29162ded69b85d464ce10b0661238cbf9d76ccbfc053d5f9',
        'prev/D5.npz':'e86072065366974a51884b48960b026ef9549605ef6f3210c0cddf6384362aeb',
        'prev/KP.npz':'019d6e193ec14b754ce79dd8fdf7c39bfcae36b95cb1e8844c4aa06ac8c7dd76'}
    files={k:(Path(os.environ['ARCHIVE'])/k).read_bytes() for k in hashes}
    out={}
    for k,v in files.items():
        assert hashlib.sha256(v).hexdigest()==hashes[k]
        pack=np.load(io.BytesIO(v))
        if 'deep' in k:out[k[:2],'channel_attention']=pack['channel']
        elif 'D4' in k:out['D4','boost']=pack['boost']
        else:out[('D7' if 'KP' in k else k[5:7]),'mlp']=pack['mlp']
    mod=Path(os.environ['MOD'])
    h=json.loads((mod/'verified.json').read_bytes())['checkpoints']
    arr=[]
    for fold in ('psp-to-solo-grid','solo-to-psp-grid'):
        paths=[f'runs/D3_{fold}_DLinear_{seed}.npz' for seed in (17,43)]
        for k in paths:assert sha(mod/k)==h[k]
        arr.append(np.stack([np.load(mod/k)['pred'].ravel() for k in paths]))
    out['D3','DLinear']=np.concatenate(arr,axis=1)
    s,=dataset('D6').splits()
    for n in [27,81]:
        def matrix(z):
            d=z.issue.astype('U10').astype('datetime64[D]').astype(int)
            lookup=dict(zip(d,z.x[:,0]))
            x=np.array([[lookup.get(i-j,np.nan) for j in range(n-1,-1,-1)] for i in d])
            valid=np.isfinite(x);ix=np.maximum.accumulate(np.where(valid,np.arange(n),-1),axis=1)
            return np.take_along_axis(x,np.where(ix>=0,ix,valid.argmax(1)[:,None]),axis=1)
        X,Y=matrix(s.train),matrix(s.test)
        p=np.where(np.isfinite(s.test.x[:,0]),s.test.x[:,0],s.test.x[:,3])
        for lead in [21,45,69]:
            i,j=[np.isfinite(z.x[:,0])&(z.x[:,4]==lead) for z in (s.train,s.test)]
            beta=np.linalg.lstsq(X[i],s.train.y[i],rcond=None)[0]
            p[j]=np.maximum(0,Y[j]@beta)
        out['D6','Direct'+str(n)]=p[None]
    print('shapes',[(k,v.shape) for k,v in out.items()],flush=True)
    return out
def run():
    saved_preds=saved();ranking=read(OUT/'primary.csv')
    result=[]
    for t,parts,N in fetch():
        r,=[a for a in ranking if a['task']==t]
        first,second=sorted([k for k,v in list(r.items())[8:] if v],key=lambda k:float(r[k]))[:2]
        models=list(dict.fromkeys([first,second,'ridge']))
        panels=[];idx={}
        for a in parts:
            ll=[];start=0
            for name in models:
                if name in ('ridge','LightGBM','CatBoost'):
                    x=a.loss[:,[['ridge','LightGBM','CatBoost'].index(name)]]
                else:
                    arr=np.atleast_2d(saved_preds[t,name])
                    assert arr.shape[1]==N
                    x=np.abs(arr[:,a.index].T-a.y[:,None])
                    if t!='D6':x=x**2
                avg=np.mean([x[a.orbits==u].mean(0) for u in np.unique(a.orbits)],0) if t=='D3' else x.mean(0)
                if t in ('D1','D2','D3'):avg=np.sqrt(avg)
                check(avg.mean(),float(a.ref[name]),1e-7)
                idx[name]=list(range(start,start+x.shape[1]));start+=x.shape[1]
                ll.append(x)
            panels.append(SimpleNamespace(loss=np.column_stack(ll),dates=a.dates,orbits=a.orbits))
        span=0 if t=='D3' else 28
        _,samples=draws(t,panels,span,20261219+int(t[-1])*100+span)
        for other in models[1:]:
            d=samples[:,idx[other]].mean(1)-samples[:,idx[first]].mean(1)
            point=float(r[other])-float(r[first])
            values=mde(point,d)
            result.append(dict(task=t,leader=first,reference=other,leader_loss=r[first],reference_loss=r[other],
                           **{k:values[k] for k in ['advantage','lo','hi','mde80_gain','mde80_loss']}))
            print(first,other,*[round(float(values[k]),6) for k in ['advantage','lo','hi','mde80_gain']],flush=True)
    write('exploratory_leaders',result)
if __name__=='__main__':run()
