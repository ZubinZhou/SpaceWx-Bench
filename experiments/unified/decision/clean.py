"""Self-test the public comparison kit in a fresh directory. No training or API access."""
from pathlib import Path
import sys,subprocess as sp,csv,zipfile,hashlib,math,json
def rows(f):
 with Path(f).open(encoding='utf-8-sig',newline='') as g:return list(csv.DictReader(g))
def test(repo,home):
 z=repo/'kits/SpaceWx-Bench-Compare.zip'
 home.mkdir()
 with zipfile.ZipFile(z) as f:f.extractall(home)
 hashes={s[66:]:s[:64] for s in (home/'SHA256SUMS').read_text().splitlines()}
 assert {p.relative_to(home).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in home.rglob('*') if p.is_file() and p!=home/'SHA256SUMS'}==hashes
 def call(*a):sp.run([sys.executable,'-B','benchmark.py',*a],cwd=home,check=True)
 call('matrix','--out','core')
 sys.path.insert(0,str(home/'experiments/certify'))
 from tasks import load
 from guarantees import check
 pairs=rows(home/'core/pairs.csv');assert len(pairs)==48
 seen=set()
 for k,make in load.items():
  for t in make(**({'joint':True} if k=='KP' else {})):
   for r in pairs:
    if r['task']!=k or r['period']!=t.period:continue
    assert r['calendar']==t.calendar
    for side in ['low','high']:
     ids=list(map(int,r[side+'_ids'].split()))
     check(t,ids);v=t.direct(ids)
     assert v[r['a']][0]-v[r['b']][0]==int(r[side])
     seen.add((k,t.period,r['a'],r['b'],side))
 assert len(seen)==96
 call('prepare','KP','--out','data')
 q=rows(home/'data/queries.csv')
 with (home/'new.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['id','p'])
  for x in q:
   p=float(x['native']);v=x['bulletin_kp']
   w.writerow([x['id'],p if not v else .5*p+.5/(1+math.exp(4.5-float(v)))])
 call('compare','KP','--data','data','--predictions','new.csv','--reference','linear','--out','trial')
 call('replay','KP','--report','trial','--out','checked')
 assert json.loads((home/'trial/witnesses.json').read_bytes())['protocol']=='joint-5'
 print('kit files',len(hashes)+1,'endpoint checks',len(seen),'new service options',len(q))
if __name__=='__main__':test(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
