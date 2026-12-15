"""Reassemble the exact release from its two checked-out Git trees, offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_STORED, ZipFile, ZipInfo

HERE=Path(__file__).resolve().parent
BASE="SpaceWx-Bench-"
BUNDLE=BASE+"Submission.zip"
PAPER={BASE+"KDD-2027-Overleaf.zip",BASE+"KDD-2027-preview.pdf"}


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def location(root,key):
    path=(root/key).resolve()
    need(path.is_relative_to(root.resolve()) and path.is_file(),"Missing or unsafe "+key)
    return path


def make(mapping,out):
    with ZipFile(out,"x",compression=ZIP_STORED) as z:
        for k,blob in sorted(mapping.items()):
            obj=ZipInfo(k,(2026,12,15,0,0,0))
            obj.create_system=3
            obj.external_attr=0o100644<<16
            z.writestr(obj,blob)
    return sha256(out.read_bytes()).hexdigest()


def recover(code,full,out,digest):
    need(re.fullmatch("[0-9a-f]{64}",digest) is not None,"Expected SHA-256")
    index=location(code,"MANIFEST.json").read_bytes()
    manifest=json.loads(index)
    loaded={"MANIFEST.json":index}
    joint=full/"companions/increment/joint"
    for key,wanted in manifest["files"].items():
        if key in PAPER:
            base=joint/"submission"
        elif key==BASE+"Article.zip":
            base=joint/"paper"
        elif key==BASE+"Direction.zip":
            base=joint/"direction"
        else:
            base=code
        payload=location(base,key).read_bytes()
        need(sha256(payload).hexdigest()==wanted,"Wrong Git bytes for "+key)
        loaded[key]=payload
    need(len(loaded)==22 and BUNDLE not in loaded, "Wrong inventory")
    signature=make(loaded,out)
    need(signature==digest,"Result differs from the release record")
    return signature


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full",type=Path,help="Root of the materials checkout")
    parser.add_argument("out",type=Path,help="New ZIP path")
    parser.add_argument("sha256",help="Package digest from the paired release record")
    args=parser.parse_args()
    need(sys.version_info[:2]==(3,11),"Use Python 3.11")
    print(recover(HERE,args.full,args.out,args.sha256))
