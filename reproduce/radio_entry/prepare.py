"""Rebuild the offline Review archive from the pinned Paired archive."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_STORED, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
LOCK = "0a01bc73b1c5bf3c48ebecde304c9b7db15dbc19ce7e92549fa2d51729cdd5e2"
FILES = ("README.md changed_table.py check_revisions.py prepare.py review.py revisions.md "
         "revisions.py roundtrip.py submitted.py test_revisions.py").split()


def prepare(prior,out):
    if sha256(prior.read_bytes()).hexdigest()!=LOCK:
        raise ValueError("Paired edition")
    entries={k:(HERE/k).read_bytes() for k in FILES}
    entries["SpaceWx-Bench-Paired.zip"]=prior.read_bytes()
    with ZipFile(prior) as z:
        for k in ("LICENSE","requirements.txt","refit.txt"):
            entries[k]=z.read(k)
    entries["SHA256SUMS"]="".join(sha256(v).hexdigest()+"  "+k+"\n"
                                   for k,v in sorted(entries.items())).encode("ascii")
    with ZipFile(out,"x") as z:
        for name,v in sorted(entries.items()):
            item=ZipInfo(name,(2026,12,15,0,0,0))
            item.create_system=3
            item.external_attr=0o100644<<16
            method=ZIP_STORED if name.endswith(".zip") else ZIP_DEFLATED
            z.writestr(item,v,compress_type=method,compresslevel=None if method==ZIP_STORED else 9)
    print(len(entries),sha256(out.read_bytes()).hexdigest(),out.name)


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("paired",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    prepare(a.paired,a.out)
