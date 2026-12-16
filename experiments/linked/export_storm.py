"""Whitelist aggregate releases and numeric TCN parameters. Never export case probabilities."""
from pathlib import Path
import argparse
import io
import zipfile
import json
import hashlib
import numpy as np

FIELDS = {'steps', 'python', 'numpy', 'torch', 'hip', 'sklearn', 'parameters', 'losses', 'orders',
          'seed', 'year', 'view', 'model', 'predictions', 'test', 'train', 'bundle', 'code'}
SIZES = {'embed.weight': (32, 15), 'embed.bias': (32,), 'norm.weight': (32,), 'norm.bias': (32,),
         'head.weight': (5, 36), 'head.bias': (5,)}
for j in range(6):
    for layer, size in {'norm.weight': (32,), 'norm.bias': (32,), 'map.weight': (32, 96),
                        'map.bias': (32,)}.items():
        SIZES[f'blocks.{j}.{layer}'] = size


def require(flag, why):
    if not flag:
        raise ValueError(why)


def emit(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, indent=2)+'\n').encode()


def pack(args, extra=False):
    seal = args.summary/'sealed.json'
    inputs = json.loads(seal.read_bytes())
    checks = {}
    for audit in sorted(args.audits.glob('*.json')):
        z = json.loads(audit.read_bytes())
        checks.update(z['checks'])
    require(len(checks) == (24 if extra else 136) and set(checks) == set(inputs), 'independent audits missing')
    export = {k: (args.summary/k).read_bytes() for k in
              ['blocks.csv', 'daily.csv', 'rolling.csv', 'support.csv', 'sealed.json']}
    if extra:
        export['challenge.csv'] = (args.summary/'challenge.csv').read_bytes()
    receipts = {}
    for key in inputs:
        f = args.fits/(key+'.npz')
        require(hashlib.sha256(f.read_bytes()).hexdigest() == inputs[key], 'sealed input')
        if key.endswith('_P'):
            require(checks[key] == 0., 'empirical verification')
            continue
        doc = json.loads((args.fits/(key+'.json')).read_bytes())
        require(doc['bundle'] == inputs[key], 'changed bundle')
        receipts[key] = {k: v for k, v in doc.items() if k in FIELDS}
        if doc['model'] == 'tree':
            require(checks[key] <= 1e-12, 'tree verification')
            continue
        require(doc['model'] == 'tcn' and checks[key] <= 3e-5, 'TCN verification')
        with np.load(f, allow_pickle=False) as z:
            require(set(z.files) == set(SIZES) | {'p'}, 'unexpected arrays')
            params = {k: z[k] for k in SIZES}
        for k, a in params.items():
            require(a.shape == SIZES[k] and a.dtype.str == '<f4' and np.isfinite(a).all(), k)
        stream = io.BytesIO()
        np.savez(stream, **params)
        data = stream.getvalue()
        receipts[key]['weights'] = hashlib.sha256(data).hexdigest()
        export['weights/'+key+'.npz'] = data
    require((len(receipts), len(export)) == ((24, 30) if extra else (128, 101)), 'release size')
    export['fits.json'] = emit(receipts)
    export['cpu.json'] = emit(checks)
    with zipfile.ZipFile(args.dest, 'x', zipfile.ZIP_DEFLATED) as arc:
        for k, b in sorted(export.items()):
            info = zipfile.ZipInfo(k, (2026, 12, 13, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            arc.writestr(info, b)
    print(len(export), len(checks), max(checks.values()), hashlib.sha256(args.dest.read_bytes()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ['fits', 'summary', 'audits', 'dest']:
        parser.add_argument(k, type=Path)
    pack(parser.parse_args())
