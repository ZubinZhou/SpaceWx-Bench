"""Compare both signed-log normalizations on explicitly synthetic finite float32 pixels."""
from argparse import ArgumentParser
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np

SOURCE_SHA="625e4c167b6f4d9c6fd2235a5db111e81937251e910457884e0acdce9159dbf5"
SCALER_SHA="a944e8f1bcdc2e5ed9b30cb53e0525ec40625515d09cc8745647111015b2b487"

def check(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected: raise ValueError(path)

def params(path):
    result={}
    for line in path.read_text(encoding="utf8").splitlines():
        if not line.lstrip():continue
        if line==line.lstrip():
            name=line.rstrip(":")
            result[name]={}
        else:
            key,_,value=line.strip().partition(":")
            if key in ("sl_scale_factor","mean","std","epsilon"):
                result[name][key]=float(value)
    if len(result)!=13 or any(len(r)!=4 for r in result.values()):raise ValueError("Unexpected scalers")
    return result

def run(archive,scalers,out):
    check(archive,SOURCE_SHA);check(scalers,SCALER_SHA)
    with ZipFile(archive) as z:
        n,=[n for n in z.namelist() if n.endswith("/surya/datasets/transformations.py")]
        contents=z.read(n)
    tree=ast.parse(contents.decode())
    cls,=[c for c in tree.body if isinstance(c,ast.ClassDef) and c.name=="StandardScaler"]
    # Execute the official two elementwise functions verbatim, outside xarray's dispatch.
    ns={"np":np,"xr":SimpleNamespace(DataArray=object)}
    methods=[m for m in cls.body if isinstance(m,ast.FunctionDef) and m.name in ("_signum_log_transform","_transform")]
    exec(compile(ast.Module(body=methods,type_ignores=[]),n,"exec"),ns)
    # Native netCDF channel dtype is float32. The chosen values are artificial and include negative intensities.
    pixels=np.array([-10000.0,-1000.25,-100.5,-1.0,0.0,1.0,100.5,1000.25,10000.0],dtype="<f4")
    rows={}
    for channel,p in params(scalers).items():
        official=SimpleNamespace(**{k:np.float32(v) for k,v in p.items()})
        direct=ns["_transform"](official,ns["_signum_log_transform"](official,pixels))
        values=pixels.astype("float64")*p["sl_scale_factor"]
        history=((np.sign(values)*np.log1p(np.abs(values))-p["mean"])/(p["std"]+p["epsilon"])).astype("<f4")
        err=np.abs(direct.astype("float64")-history.astype("float64"))
        k=int(np.argmax(err))
        rows[channel]=dict(max_abs=float(err[k]),differing_float32_values=int(np.sum(err!=0)),input=float(pixels[k]),official=float(direct[k]),historic=float(history[k]))
    worst=max(rows,key=lambda name:rows[name]["max_abs"])
    receipt=dict(kind="synthetic pixels, normalized feature units",source_module_sha256=hashlib.sha256(contents).hexdigest(),
        scaler_sha256=SCALER_SHA,numpy=np.__version__,pixels=pixels.tolist(),per_channel=rows,max_channel=worst,
        max_abs=rows[worst]["max_abs"],different=int(sum(r["differing_float32_values"] for r in rows.values())),
        comparisons=len(rows)*len(pixels))
    out.write_bytes((json.dumps(receipt,indent=2,sort_keys=True)+"\n").encode())
    print(worst,rows[worst],receipt["different"],receipt["comparisons"])
if __name__=="__main__":
    p=ArgumentParser()
    for key in ("code","scalers","out"):p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args();run(a.code,a.scalers,a.out)
