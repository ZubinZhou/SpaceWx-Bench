"""Build the paper's portable evidence ZIP from the matching published branches."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

HERE=Path(__file__).resolve().parent
BOOK="companions/increment/paper/"
PRIOR="companions/increment/paired/SpaceWx-Bench-Paired.zip"
NAMES={"check.py":"reproduce/check_article.py","README.md":"reproduce/EVIDENCE.md",
       "requirements.txt":"experiments/increment/requirements.txt",
       "refit.txt":"experiments/increment/refit.txt"}


def build(companions,out):
    dist=companions.parent
    manifest=dist/BOOK/"MANIFEST.json"
    files=json.loads(manifest.read_bytes())["files"]
    data={"MANIFEST.json":manifest.read_bytes()}
    for name,sig in files.items():
        root=dist if name.startswith("companions/") else HERE.parent
        item=NAMES.get(name,name)
        if Path(item).is_absolute() or "\\" in item or ".." in item.split("/") or not (
                root/item).resolve().is_relative_to(root.resolve()):
            raise ValueError(item)
        v=(root/item).read_bytes()
        if sha256(v).hexdigest()!=sig:
            raise ValueError("Wrong version of "+name)
        if name!=PRIOR:
            data[name]=v
    with ZipFile(out,"x") as z:
        for k,v in sorted(data.items()):
            info=ZipInfo(k,(2026,12,15,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            store=k.endswith((".zip",".pdf"))
            z.writestr(info,v,compress_type=ZIP_STORED if store else ZIP_DEFLATED,
                       compresslevel=None if store else 9)
    print(len(data),out.stat().st_size,sha256(out.read_bytes()).hexdigest())


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("companions",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    build(args.companions.resolve(),args.out.resolve())
