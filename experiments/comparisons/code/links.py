from join_ops import *
sys.path.insert(0,str(B))
import service as sv
from collections import Counter
db=records()
f=sv.t.flare;data=f.source()
from spacewx.core import read
other={v['target_utc'] for v in read('D4','verify')}
stock=read('KP','test')
joined={(v['issue_utc'],v['target_utc']) for v in stock if v['target_utc'] in other}
assert len(joined)==9656
out=[];details=[];replayed=set()
for n in sv.t.entrant.PANELS[1:]:
 d=sv.t.outcomes(sv.t.panel(sv.t.BANK,n));yr='20'+n[-2:]
 calls=[eligible(db,i,t)[::-1] for i,t in zip(d.issue,d.target)]
 ids=[[d.files[j] for j in row if j>=0] for row in d.ids]
 assert [[r[-1] for r in c] for c in calls]==ids
 keys=[(i,t) for i,t in zip(d.issue,d.target)]
 assert len(set(keys))==len(keys) and set(keys)<=joined
 replayed.update(keys)
 alt=Counter(v for row in ids for v in row[1:])
 primary=Counter(row[0] for row in ids if row)
 fl=Counter(v for day in data['panels'][yr].values() if day['y'] is not None for _,_,links,_ in day['rows'] for _,v in links)
 files=set(alt)|set(primary)
 late=sum(bool(q) and q[-1][1]>i for i,t in keys for q in [eligible(db,i,t,'scheduled')])
 out.append(dict(year=yr,calls=len(ids),targets=d.t,primary=sum(primary.values()),backup=sum(alt.values()),eligible=sum(primary.values())+sum(alt.values()),chains=sum(len(x)>1 for x in ids),files=len(files),no_record=sum(not x for x in ids),max_fanout=max((primary+alt).values()),both_roles=len(set(primary)&set(alt)),r2_names=len(fl),r2_edges=sum(fl.values()),shared_names=len(files&set(fl)),nominal_future=late))
 for v in sorted(files|set(fl)):details.append(dict(year=yr,name=v,primary=primary[v],backup=alt[v],flare_links=fl[v]))
assert len(replayed)==9648
save('outside_replay',[dict(issue=i,target=t,lead=next(v['lead'] for v in stock if v['issue_utc']==i and v['target_utc']==t)) for i,t in sorted(joined-replayed)])
save('links',out);save('fanout',details)
