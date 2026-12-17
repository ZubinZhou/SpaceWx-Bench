"""One optional check of the locked provider edition. No alternative or new versions."""
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import json, sys
from urllib.error import HTTPError,URLError
import ssl

def probe():
    root=Path(__file__).resolve().parent
    source="f5feef78cff4e2de4e661d2e2438a1d90401579c7e91e807dccf190bfa027962"
    version="68f722d4755cf7a6f1a3ee8d535640fd72ce99f276ca0eb349193b69f985cc56"
    def sha(p):return sha256(p.read_bytes()).hexdigest()
    if sha(root/"cache.py")!=source or sha(root/"version.json")!=version:
        raise ValueError("Wrong code or manifest")
    dest=Path(sys.argv[1]).resolve()
    dest.mkdir(exist_ok=False)
    meta=json.loads((root/"version.json").read_bytes())
    note=dict(tool=sha(Path(__file__)),cache=source,manifest=version,end_utc_exclusive=meta["end_utc_exclusive"],
              provider_timestamp_required=meta["last_modified"],url=meta["url"],checked_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    sys.path.insert(0,str(root))
    import cache
    if cache.STAMP!=meta["last_modified"] or cache.PREFIX!=meta["prefix_sha256"]:
        raise ValueError("Unexpected version")
    try:
        cache.obtain(dest,2026)
    except HTTPError as exc:
        note.update(status="http_response",code=exc.code)
    except URLError as exc:
        note.update(status="connection_failed",error=type(exc.reason).__name__)
    except (TimeoutError,ConnectionError,ssl.SSLError) as exc:
        note.update(status="transport_failed",error=type(exc).__name__)
    except ValueError as exc:
        note.update(status="version_or_format_check_failed",error=str(exc)[:160])
    else:
        f=dest/cache.NEW
        if sha(f)!=meta["prefix_sha256"] or f.stat().st_size!=meta["prefix_bytes"]:
            raise ValueError("Unexpected response")
        note.update(status="locked_prefix_verified",sha256=sha(f),bytes=f.stat().st_size,hours=meta["hours"])
    with (dest/"edition.json").open("x",encoding="ascii",newline="\n")as f:
        f.write(json.dumps(note,sort_keys=True,indent=2)+"\n")
    print(note["checked_utc"],note["status"],note.get("error",""),note.get("code",""),sha(dest/"edition.json"))

if __name__=="__main__":probe()
