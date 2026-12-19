"""Use the released pure-Python scoring definitions, with the native optimization engine omitted."""
from p0common import *
import types
def load():
    if 'protocol' in sys.modules:return sys.modules['protocol']
    directory=E/'unified/matrix'
    source=directory/'protocol.py'
    header,marker,_=source.read_text(encoding='utf8').partition('lib=ct.CDLL')
    assert marker and 'def raw(' in header
    mod=types.ModuleType('protocol');mod.__file__=str(source)
    sys.modules['protocol']=mod;sys.path.insert(0,str(directory))
    prev=Path.cwd()
    try:
        os.chdir(Path(os.environ['SCR']).resolve())
        exec(compile(header,str(source),'exec'),vars(mod))
    finally:os.chdir(prev)
    return mod
if __name__=='__main__':
    p=load()
    for t in p.setup()[0]:
        if (t.task,t.rule) in [('KP','joint5'),('D5','original')]:
            print(t.period,t.task,t.n,t.names, list(t.metrics),flush=True)
            for m,units in t.metrics.items():
                D,g=p.raw(t,units,len(t.names));print(m,D.shape,g[:4],flush=True)


