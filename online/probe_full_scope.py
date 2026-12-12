"""Check the two excluded historical C2 registrations against today's listed public endpoints."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
EXCLUDES=("omni/omni2_2026.dat","kp_f107/Kp_ap_Ap_SN_F107_since_1932.txt")
def probe(kit, out):
    sys.path.insert(0,str(kit.resolve()/"r2"))
    from fetch_public import inventory,alternatives,get
    entries=dict(inventory(kit/"r2/public_manifest.zip"))
    def check(name):
        source=entries[name]
        rows=[get(url)[0] for url in alternatives(name,source["url"])]
        matches=[row["url"] for row in rows if row.get("sha256")==source["sha256"]]
        status="exact" if matches else ("version_mismatch" if any("sha256" in row for row in rows) else "unreachable")
        return dict(registered=name,expected_sha256=source["sha256"],responses=rows,status=status)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(check,EXCLUDES))
    out.write_bytes((json.dumps(dict(checked_utc=datetime.now(timezone.utc).isoformat(),
        scope="registered URLs and the candidate's explicit source mirrors",results=results),indent=2)+"\n").encode())
    print([x["status"] for x in results])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kit",type=Path,required=True,help="extracted v1.1.0 directory")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    probe(a.kit,a.out)
