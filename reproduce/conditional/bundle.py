"""Bundle the original archive without modifying it. From a project source checkout."""
from pathlib import Path
from hashlib import sha256
import argparse
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,ZIP_STORED

HERE = Path(__file__).resolve().parent
EXACT = "e596cb1de71e3d4c1177fbc6e8976f9030fbcdae5619ab406727dcc2662283e7"
PROGRAMS = ["conditional","report_limits","check_limits","test_limits","elements","display","bundle"]
DOC = ["README.md","arrival.md","expected.json"]


def files(archive):
    zip_name = "SpaceWx-Bench-Increments.zip"
    if sha256(archive.read_bytes()).hexdigest()!=EXACT:
        raise ValueError("Wrong package version")
    data = {k:(HERE/k).read_bytes() for k in DOC+[name+".py" for name in PROGRAMS]}
    data[zip_name] = archive.read_bytes()
    with ZipFile(archive) as z:
        for k in ("requirements.txt","refit.txt"):
            data[k] = z.read("experiments/increment/"+k)
        data["LICENSE"] = z.read("LICENSE")
    data["SHA256SUMS"] = "".join(sha256(b).hexdigest()+"  "+k+"\n"
                                  for k,b in sorted(data.items())).encode("ascii")
    return data


def bundle(src,dest):
    data = files(src)
    with ZipFile(dest,"x") as z:
        for name,v in sorted(data.items()):
            item = ZipInfo(name,(2026,12,14,0,0,0))
            item.create_system=3
            item.external_attr=0o100644<<16
            method = ZIP_STORED if name.endswith(".zip") else ZIP_DEFLATED
            z.writestr(item,v,compress_type=method,compresslevel=None if method==ZIP_STORED else 9)
    print(len(data),sha256(dest.read_bytes()).hexdigest(),dest.name)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("increment",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    bundle(args.increment,args.out)
