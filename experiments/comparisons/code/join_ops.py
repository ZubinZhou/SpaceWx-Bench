from base_exp import *
from collections import defaultdict
import datetime as dt
PATHS=[E/'kp'/folder/'updates.csv' for folder in ('data','data-2026')]
def records():
 a=defaultdict(list)
 for f in PATHS:
  for v in rd(f):
   if v['issued_utc'] and v['kp_thirds']:
    a[v['target_utc']].append((v['scheduled_utc'],v['issued_utc'],v['modified_utc'],float(v['kp_thirds']),v['file']))
 return {u:sorted(v) for u,v in a.items()}
def eligible(db,issue,target,mode='header'):
 return [q for q in db.get(target,[]) if q[0]<=issue and (mode=='scheduled' or q[1]<=issue) and (mode!='modified' or q[2]<=issue)]
def compact(rows):
 return [(r['issue_utc'],r['target_utc'],r['slot_utc'],r['printed_utc'],r['kp_thirds']) for r in rows]
def recreate(keys,db):
 out=[]
 for issue,target in keys:
  eligible_rows=eligible(db,issue,target)
  a=eligible_rows[-1] if eligible_rows else None
  out.append((issue,target,a[0] if a else '',a[1] if a else '',str(int(a[3])) if a else ''))
 return out
