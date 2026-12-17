import os,sys,subprocess,time,json
from storm import *
from net import neural,tabular
data=Path(os.environ['OMNI'])
out=Path('fits')
yrs=range(2000,2005)
def build(y):
    train=np.vstack([bins(data,k,hours(k)-648*(k==y-1),True) for k in range(y-12,y)])
    idx=np.arange(hours(y-12)+72,len(train)-7,3)
    assert idx[-1]+7<len(train) and len(idx)>31000
    X=train[idx[:,None]+np.arange(-73,-25),:5]
    Y=labels(train,idx)
    assert np.isfinite(Y).all()
    Y[:,:2]=(Y[:,:2]-Y[:,:2].mean(0))/Y[:,:2].std(0)
    u=np.arange(48,hours(y)-24,3)
    first=bins(data,y-1,hours(y-1),False)[-1:]
    stream=np.vstack((first,bins(data,y,int(u[-1]-1),False)))
    test=stream[u[:,None]+np.arange(-48,0)]
    assert np.array_equal(test[:,-1],stream[u-1],equal_nan=True) and len(u)==hours(y)//3-24
    return X,Y,test
def pack(x,v,m,s):
    z,r=encode(x,'H' if v=='H' else 'S',m,s)
    if v in 'ML':z[:,-1,[5,10]]=1
    if v=='L':z[:,-1,0]=r[:,0]
    if v in 'LH':assert np.array_equal(z[:,-1,0],r[:,0])
    if v in 'SM':assert not z[:,24:,0].any()
    return z,r
def check():
    assert sha(Path('PLAN.md'))=='bdc5910a3e069828277a12e5dd8ad017777a71826b1d9bf4e2afc5c6a83a3ff2'
    for k in range(1988,2005):assert sha(data/f'omni2_{k}.dat')==locked('years.json',PIN)[str(k)]
    tr,y,t=build(2000)
    m=np.nanmean(tr,(0,1));s=np.nanstd(tr,(0,1))
    cases=[pack(t,v,m,s) for v in 'SMLH']
    assert all(np.array_equal(a[1],cases[0][1]) for a in cases)
    assert np.all(cases[1][0][:,-1,5]==1)
    assert np.all(cases[0][0][:,-1,5]==0)
    print('checked',tr.shape,y.shape,t.shape)
def main(seed):
    out.mkdir(exist_ok=True)
    code={k:sha(Path(k)) for k in ('net.py','run.py','storm.py','years.json','PLAN.md')}
    bus='cpu'
    if seed:
        import torch
        assert torch.cuda.device_count()==1 and torch.cuda.mem_get_info()[0]>6e9
        prop=torch.cuda.get_device_properties(0)
        assert torch.version.cuda
        bus=os.environ.get('EXPECTED_BUS','unspecified')
        print(os.getpid(),os.environ.get('CUDA_VISIBLE_DEVICES','default'),bus,prop,torch.cuda.mem_get_info())
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        torch.backends.cudnn.deterministic=True
    for y in yrs:
        tr,Y,test=build(y)
        mu=np.nanmean(tr,(0,1));sd=np.nanstd(tr,(0,1))
        for arch in (['TCN','GRU','MLP'] if seed else ['Tree']):
            fit=neural('cuda',None,arch) if seed else tabular
            paired=None
            for v in ('SMLH' if seed else 'SH'):
                name=out/f'{y}_{arch}_{v}_{seed}'
                ck=name.with_suffix('.npz');note=name.with_suffix('.json')
                if not note.exists():
                    start=time.monotonic()
                    a,b=[pack(t,v,mu,sd) for t in (tr,test)]
                    p,state,z=fit(a,Y,b,seed or 11)
                    assert p.shape==(len(test),3) and np.all((p>=0)&(p<=1))
                    if seed:assert z['steps']==384 and np.isfinite(z['losses']).all()
                    np.savez(ck,p=p,**state)
                    z.update(name=name.name,code=code,train=len(tr),n=len(test),stamp=sha(ck),pred=array_id(p),bus=bus,
                       runtime=time.monotonic()-start,train_id=array_id(tr),test_id=array_id(test),y_id=array_id(Y))
                    note.write_text(json.dumps(z,allow_nan=False))
                z=json.loads(note.read_bytes())
                assert z['code']==code and z['stamp']==sha(ck)
                if seed:
                    current=z['initial'],z['orders']
                    assert paired is None or paired==current
                    paired=current
                print(name,z['steps'],round(z['runtime'],2),flush=True)
if __name__=='__main__':
    check()
    if sys.argv[1]!='check':main(int(sys.argv[1]))
