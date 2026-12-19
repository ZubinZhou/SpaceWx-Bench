"""Recompute in separate processes. Raw data and archived forecasts remain private."""
from pathlib import Path
import os, hashlib, csv, json, sys
import numpy as np
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'
OUT.mkdir(exist_ok=True)
E=Path(os.environ.get('EXPERIMENTS','experiments')).resolve()
def read(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name,rows):
    assert rows
    with (OUT/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def check(x,y,atol=1e-8):
    np.testing.assert_allclose(x,y,rtol=0,atol=atol)
def check_plan():
    if not __debug__ or sha(ROOT/'DESIGN.md')!='9ca88609854c5ac3ecd5836bb818b97479b75a3db89777da4724600b0c4b7040':
        raise RuntimeError('Use unmodified plan and normal Python')
check_plan()

