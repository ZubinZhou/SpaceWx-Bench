from pathlib import Path
import hashlib,urllib.request as req,json,sys
HERE=Path(__file__).resolve().parent
U=Path.cwd()/'external-results'
U.mkdir(exist_ok=True)
def fetch():
 for name,meta in json.loads((HERE/'sources.json').read_bytes()).items():
  if '--speed-only' in sys.argv and name not in ['test.csv','train.csv','README.md']:continue
  p=U/'vendor'/name
  assert p.resolve().is_relative_to((U/'vendor').resolve())
  if p.exists():body=p.read_bytes()
  else:
   with req.urlopen(meta['url'],timeout=90) as r:body=r.read()
  assert hashlib.sha256(body).hexdigest()==meta['sha256'],name
  if not p.exists():
   p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body)
if __name__=='__main__':fetch()
