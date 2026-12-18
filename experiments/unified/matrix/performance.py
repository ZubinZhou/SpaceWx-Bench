from protocol import *
from statistics import median
from collections import defaultdict
def select(data,**args):
 return [x for x in data if all(x[k]==str(v) for k,v in args.items())]
def flip(x,prefix=''):
 return int(x[prefix+'low'])<0<int(x[prefix+'high'])
def strict(x,prefix=''):
 return int(x[prefix+'low'])>0 or int(x[prefix+'high'])<0
def err(x,p):
 a=int(x[p+'low'])-int(x['low']);b=int(x['high'])-int(x[p+'high'])
 assert min(a,b)>=0
 return max(a,b)/int(x['den'])
methods=read('out/methods.csv');cost=read('out/timing.csv');samples=read('out/samples.csv')
key=lambda x:tuple(x[k] for k in ('task','period','metric','runs','a','b'))
ref={key(r):r for r in methods}
assert len(ref)==len(methods)==264
d=defaultdict(list)
for x in samples:
 y=ref[key(x)];x.update(low=y['low'],high=y['high'])
 d[key(x)+(x['seed'],)].append(err(x,'sample_'))
assert len(d)==264*20 and all(len(v)==3 and v==sorted(v,reverse=True) for v in d.values())
groups=[('KP','H'),('KP','U'),('D5','H'),('D6','negMAE')]
def rows():
 for task,metric in groups:
  for R in ['2','4','free']+(['9/4'] if task=='KP' else []):
   def choose(xs):
    return [x for x in xs if x['task']==task and x['metric']==metric and x['runs']==(R if R!='9/4' else ('9' if x['period']=='2025' else '4'))]
   g=choose(methods);t=choose(cost);s=choose(samples)
   def runtime(method):
    return round(1000*sum(median([float(x['seconds']) for x in t if x['period']==y and x['method']==method]) for y in set(x['period']for x in t)),3)
   z=dict(task=task,metric=metric,runs=R,n=len(g),strict=sum(map(strict,g)),basic=sum(strict(x,'basic_')for x in g),bound=sum(strict(x,'bound_') for x in g),true_flip=sum(map(flip,g)),greedy_flip=sum(flip(x,'greedy_')for x in g),greedy_exact=sum(err(x,'greedy_')==0 for x in g),greedy_worst=max(err(x,'greedy_') for x in g),exact_ms=runtime('minimum'),greedy_ms=runtime('greedy'),file_ms=runtime('file_local'))
   for B in (100,1000,10000):
    v=select(s,B=B)
    assert len(v)==len(g)*20
    freq=[sum(flip(x,'sample_') for x in v if int(x['seed'])==i) for i in range(20261218,20261238)]
    errors=[err(x,'sample_') for x in v]
    z.update({k+str(B):r for k,r in dict(mean_found=sum(freq)/20,min_found=min(freq),max_found=max(freq),mean_error=sum(errors)/len(errors),max_error=max(errors),sample_ms=runtime('sample'+str(B))).items()})
   print(task,metric,R,*(z[k] for k in ['strict','basic','bound','true_flip','greedy_flip','greedy_exact','greedy_worst','mean_found100','mean_found1000','mean_found10000','max_error10000','exact_ms','greedy_ms','sample_ms10000']))
   yield z
save('out/benchmark.csv',list(rows()))
