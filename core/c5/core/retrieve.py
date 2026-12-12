"""Fetch only the public historical inputs from NASA SPDF and JPL."""
from pathlib import Path
import argparse, json, hashlib, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).resolve().parent
def checksum(x):return hashlib.sha256(x).hexdigest()
def fetch(pair):
    role,reg=pair
    url=reg['url']
    fn=out/Path(reg['file']).name
    if urllib.parse.urlparse(url).hostname not in {'spdf.gsfc.nasa.gov','ssd.jpl.nasa.gov'} or not url.startswith('https://'):
        raise ValueError('Invalid domain')
    try:
        if fn.exists():
            raw=fn.read_bytes()
        else:
            with urllib.request.urlopen(url,timeout=45) as resp:
                raw=resp.read(4000000)
        sha=checksum(raw)
        verdict='exact' if sha==reg['sha256'] else 'changed'
        if verdict=='changed' and role.endswith('_orbits'):
            content=json.loads(raw)['result'].split('$$SOE')[1].split('$$EOE')[0]
            if checksum(content.encode())==orbit_hash[role]: verdict='identical_vector_table'
        if verdict!='changed':
            if not fn.exists():fn.write_bytes(raw)
            note=dict(reg,sha256=sha,bytes=len(raw),original_sha256=reg['sha256'],receipt_type=verdict)
            note.pop('retrieved_utc',None)
            (out/(role+'_receipt.json')).write_text(json.dumps(note,indent=2),encoding='utf-8')
        return role,dict(status=verdict,sha256=sha,bytes=len(raw))
    except Exception as e:
        return role,dict(status='failed',error=str(e))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,default=HERE/'public_input')
    out=p.parse_args().data
    out.mkdir(exist_ok=True,parents=True)
    refs=json.loads((HERE/'results'/'receipts.json').read_bytes())['files']
    orbit_hash=json.loads((HERE/'vector_hashes.json').read_bytes())
    with ThreadPoolExecutor(max_workers=3) as pool:
        audit=dict(pool.map(fetch,refs.items()))
    (out/'fetch.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
    print({k:v['status'] for k,v in audit.items()})
    if any(v['status'] in ('failed','changed') for v in audit.values()):raise SystemExit(1)
