from p0common import *
import io
from types import SimpleNamespace
fd=Path(os.environ['FD']); mod=Path(os.environ['MOD'])
sys.path[:0]=[str(E/'neural'),str(E/'controls'),str(E.parent)]
from compare import panels,clusters
from spacewx.core import load_dataset
from spacewx.selection import ridge
from controlled import Controlled
def local(k):return Path(os.environ.get(k+'_ROOT',fd/'local'/k))
def dataset(k):
    if k in ['D4','D5','KP']:return Controlled(k)
    if k=='D6':return load_dataset(k)
    return load_dataset(k,local(k))
def remote_blobs():
    paths=json.loads((mod/'verified.json').read_bytes())['checkpoints']
    wanted=[k for k in paths if k.endswith('_CatBoost.npz') and not (mod/k).is_file()]
    if not wanted:return {}
    raise FileNotFoundError(wanted[0])
def fetch():
    extra=remote_blobs()
    audit=[]
    reg=read(fd/'splits.csv')
    refs=read(E/'findings/matrix.csv')
    hashes=json.loads((mod/'verified.json').read_bytes())['checkpoints']
    for task in ['D1','D2','D3','D4','D5','D6','D7']:
        k='KP' if task=='D7' else task
        ds=dataset(k);parts=list(ds.splits());arr=[]
        for s in parts:
            assert max(s.train.target)<min(s.val.issue) and max(s.val.target)<min(s.test.issue)
            key=f'{k}_{s.fold}'
            r,=[r for r in reg if r['prefix']==key]
            a=ridge(s.train,float(r['alpha']),k in ('D4','D5','KP'))(s.test)
            if k=='D6':a=np.maximum(a,0)
            with np.load(fd/('private/'+key+'.npz')) as m:
                check(m['reference'],a);check(m['T'],s.test.x)
            tree=fd/'private/trees'/(key+'_lightgbm_17.npz')
            d=json.loads(tree.with_suffix('.json').read_bytes())
            assert hashlib.sha256(np.load(tree)['pred'].tobytes()).hexdigest()==d['sha']
            cl='runs/'+key+'_CatBoost.npz'
            raw=extra[cl] if cl in extra else (mod/cl).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==hashes[cl]
            b=np.load(tree)['pred'].ravel(); c=np.load(io.BytesIO(raw))['pred'].ravel()
            arr.append(np.column_stack([a,b,c]))
            audit.append(dict(task=task,fold=s.fold,scheduled=len(a),lightgbm=d['sha'],catboost=hashes[cl],
                ridge=hashlib.sha256(np.ascontiguousarray(a,'<f8').tobytes()).hexdigest()))
        P=np.concatenate(arr); assert np.isfinite(P).all()
        split=panels(k,ds,parts)
        table=[r for r in refs if r['task']==task]
        entries=[]
        for j,r in enumerate(table):
            data=split[r['panel']]
            ii,tt,oo,yy=zip(*[v for v in data if v[3]!=''])
            ix=np.array(ii,int); y=np.array(yy,float)
            assert len(y)==int(r['verified']) and len(set(ii))==len(ii)
            err=abs(P[ix]-y[:,None])
            if task!='D6':err=err**2
            if task=='D3':
                avg=np.mean([err[np.array(oo)==u].mean(0) for u in sorted(set(oo))],0)
            else:avg=err.mean(0)
            if task in ['D1','D2','D3']:avg=np.sqrt(avg)
            check(avg,[float(r[n]) for n in ('ridge','LightGBM','CatBoost')])
            entries.append(SimpleNamespace(panel=r['panel'],index=ix,y=y,loss=err,scheduled=len(data),dates=np.array(tt),
                orbits=np.array(oo),alltargets=set(v[1] for v in data),ref=r))
        print(task,len(P),[(r.panel,len(r.y),len(set(r.orbits))) for r in entries],flush=True)
        yield task,entries,len(P)
    write('fold_hashes',audit)
if __name__=='__main__':list(fetch())
