"""Reassemble the six-task download from the four PDFs/archives and the matching code directory."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_STORED
import argparse
import json
import sys

PROGRAM=Path(__file__).resolve().parent
ASSETS=('SpaceWx-Bench-Submission.zip','SpaceWx-Bench-Fractions.zip',
        'SpaceWx-Bench-KDD-2027-preview.pdf','SpaceWx-Bench-KDD-2027-Overleaf.zip')


def build(source,assets,output,expected=None):
    names=json.loads((source/'MANIFEST.json').read_bytes())['files']
    members={'MANIFEST.json':(source/'MANIFEST.json').read_bytes()}
    if len(names)!=15 or not set(ASSETS).issubset(names):
        raise ValueError('Unexpected manifest')
    for key,digest in names.items():
        if key.startswith('/') or '\\' in key or ':' in key or any(s in ('.','..','') for s in key.split('/')):
            raise ValueError('Unsafe name')
        directory=assets if key in ASSETS else source
        file=directory/key
        if not file.resolve().is_relative_to(directory.resolve()):
            raise ValueError(key)
        blob=file.read_bytes()
        if sha256(blob).hexdigest()!=digest:
            raise ValueError('Different input: '+key)
        members[key]=blob
    with ZipFile(output,'x') as archive:
        for key in sorted(members):
            info=ZipInfo(key,(2026,12,15,8,0,0))
            info.create_system=3
            info.external_attr=0o100644 << 16
            archive.writestr(info,members[key],compress_type=ZIP_STORED)
    actual=sha256(output.read_bytes()).hexdigest()
    if expected is not None and actual!=expected:
        raise ValueError('Different archive digest')
    print(len(members),'members',output.stat().st_size,'bytes',actual)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('assets',type=Path,help='Directory containing the four original binary files')
    p.add_argument('output',type=Path,help='New ZIP path')
    args=p.parse_args()
    if sys.version_info[:2]!=(3,11):
        raise RuntimeError('Use the reference Python 3.11')
    build(PROGRAM,args.assets,args.output,(PROGRAM/'ARCHIVE.sha256').read_text('ascii').split()[0])
