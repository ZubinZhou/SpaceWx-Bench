"""Rebuild the Paired offline archive from the published Conditional ZIP and D2 strata."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,ZIP_STORED

HERE = Path(__file__).resolve().parent


def build(kit,strata,dest):
    if sha256(kit.read_bytes()).hexdigest()!="83882ca057b40e3c19484db134a812a93038bc7b31b80a4bcb694ee813655405":
        raise ValueError("Conditional archive")
    if sha256(strata.read_bytes()).hexdigest()!="9c058e240c3660529617f3f1311a82b0798d8a9067d46ccfa0bc461dd3661483":
        raise ValueError("D2 annual data")
    local = "README.md check_pairs.py expected.json pair_tables.py pairs.md pairs.py prepare.py run.py test_pairs.py"
    data = {k:(HERE/k).read_bytes() for k in local.split()}
    data["SpaceWx-Bench-Conditional.zip"] = kit.read_bytes()
    data["strata.csv"] = strata.read_bytes()
    with ZipFile(kit) as z:
        for k in ("requirements.txt","refit.txt","LICENSE"):
            data[k] = z.read(k)
    data["SHA256SUMS"]="".join(sha256(v).hexdigest()+"  "+k+"\n"
                                 for k,v in sorted(data.items())).encode("ascii")
    with ZipFile(dest,"x") as z:
        for name,v in sorted(data.items()):
            item = ZipInfo(name,(2026,12,14,0,0,0))
            item.create_system = 3
            item.external_attr = 0o100644<<16
            method = ZIP_STORED if name.endswith(".zip") else ZIP_DEFLATED
            z.writestr(item,v,compress_type=method,compresslevel=None if method==ZIP_STORED else 9)
    print(len(data),sha256(dest.read_bytes()).hexdigest(),dest.name)


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("conditional","strata","out"):
        p.add_argument(k,type=Path)
    a = p.parse_args()
    build(a.conditional,a.strata,a.out)
