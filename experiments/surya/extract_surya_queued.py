"""Extract frozen native Surya representations for the explicit archived input pairs."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import json
from multiprocessing import get_context
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path
import sys
from time import perf_counter
from zipfile import ZipFile

from fetch_surya_assets import WEIGHT_NAME, WEIGHT_SHA, sha
import h5py
import hdf5plugin  # Register the compression filters used in core-SDO.
import numpy as np
import torch
import yaml


SOURCE_REV = '78b827e4c9e01343210d4c896d6e915c0e03003e'
SOURCE_SHA = '625e4c167b6f4d9c6fd2235a5db111e81937251e910457884e0acdce9159dbf5'
CONFIG_SHA = '628c2189aa3e45081852a5265c575c9fbcadac1dbe37796cd7c5e72a882058b9'
SCALERS_SHA = 'a944e8f1bcdc2e5ed9b30cb53e0525ec40625515d09cc8745647111015b2b487'
WIDTH = 1280
FRAME_SHAPE = (1, 13, 2, 4096, 4096)
DECODERS = 3


def open_model(job):
    pin = [(job/'code/official-source.zip', SOURCE_SHA), (job/'code/scalers.yaml', SCALERS_SHA),
           (job/'code/config.yaml', CONFIG_SHA), (job/'assets'/WEIGHT_NAME, WEIGHT_SHA)]
    for p, expected in pin:
        if sha(p) != expected:
            raise ValueError(f'Pinned asset changed: {p.name}')
    path = job / 'code' / f'Surya-{SOURCE_REV}'
    if not path.is_dir():
        with ZipFile(pin[0][0]) as z:
            z.extractall(path.parent)
    sys.path.insert(0, str(path))
    from surya.models.helio_spectformer import HelioSpectFormer

    spec = yaml.safe_load(pin[2][0].read_text())
    channels = spec['data']['sdo_channels']
    if spec['data']['time_delta_input_minutes'] != [-60, 0] or len(channels) != 13:
        raise ValueError('Native Surya time offsets or channel count differ.')
    model = HelioSpectFormer(**spec['model'], in_chans=len(channels),
                             time_embedding={'type': 'linear', 'time_dim': 2})
    model.load_state_dict(torch.load(pin[3][0], map_location='cpu', weights_only=True), strict=True)
    model.finetune = True  # Return native final-layer tokens before the image decoder.
    model.unembed = None
    model.requires_grad_(False).eval().to(device='cuda')
    return model, channels, yaml.safe_load(pin[1][0].read_text())


def transform_pair(files, channels, scalers):
    frame = np.empty((1, len(channels), 2, 4096, 4096), dtype=np.float32)
    for step, path in enumerate(files):
        with h5py.File(path, 'r') as source:
            if source.attrs['data_time'] != path.stem:
                raise ValueError(f'Native input frame time differs: {path}')
            for i, channel in enumerate(channels):
                p = scalers[channel]
                values = np.asarray(source[channel], dtype=np.float64) * p['sl_scale_factor']
                values = (np.sign(values) * np.log1p(np.abs(values)) - p['mean']) / (p['std'] + p['epsilon'])
                if values.shape != (4096, 4096) or not np.isfinite(values).all():
                    raise ValueError(f'Invalid native input values: {path}/{channel}')
                frame[0, i, step] = values
    return frame


def encode(model, frame):
    t = torch.tensor([[1.0, 0.0]], device='cuda')
    with torch.inference_mode(), torch.autocast('cuda', dtype=torch.bfloat16):
        tokens = model({'ts': torch.from_numpy(frame).to('cuda'), 'time_delta_input': t})
    if tokens.shape != (1, 65536, WIDTH) or not torch.isfinite(tokens).all():
        raise ValueError('Invalid native Surya tokens.')
    return tokens.mean(dim=1, dtype=torch.float32)[0].cpu().numpy()


def prepare(name, job, key_rows, channels, scalers):
    start = perf_counter()
    files, evidence = [], []
    for row in key_rows:
        source = job / 'assets' / Path(row['key']).name
        receipt = json.loads(source.with_suffix('.nc.json').read_bytes())
        if receipt['etag'] != row['etag'] or sha(source) != receipt['sha256'] or source.stat().st_size != row['bytes']:
            raise ValueError(f'Native input receipt differs: {source}')
        files.append(source)
        evidence.append({k:row[k] for k in ('key', 'etag', 'bytes')} | {'sha256': receipt['sha256']})
    mem = SharedMemory(name=name)
    try:
        np.copyto(np.ndarray(FRAME_SHAPE, dtype=np.float32, buffer=mem.buf), transform_pair(files, channels, scalers))
    finally:
        mem.close()
    return evidence, perf_counter() - start


def emit(out, anchor, evidence, read_s, model, frame):
    start = perf_counter()
    torch.cuda.reset_peak_memory_stats()
    vector = encode(model, frame)
    finished = perf_counter()
    result = {'anchor_utc': anchor, 'data': evidence, 'checkpoint_sha256': WEIGHT_SHA, 'source_sha256': SOURCE_SHA,
              'extractor_sha256': sha(Path(__file__)), 'representation': 'native_4096_last_token_layer_spatial_mean',
              'inference_dtype': 'autocast_bfloat16', 'features': vector.tolist(), 'read_seconds': read_s,
              'forward_seconds': finished - start, 'peak_allocated_mb': torch.cuda.max_memory_allocated()/2**20,
              'gpu': torch.cuda.get_device_name(), 'finished_utc': datetime.now(timezone.utc).isoformat()}
    tmp = out.with_suffix('.tmp')
    tmp.write_text(json.dumps(result, allow_nan=False) + '\n', encoding='utf-8')
    tmp.replace(out)
    print(anchor, round(read_s, 2), round(result['forward_seconds'], 2), round(result['peak_allocated_mb']), flush=True)


def todo(plan, out):
    original = Path(__file__).with_name('extract_surya_initial.py')
    supported = {sha(Path(__file__))}
    if original.is_file():
        supported.add(sha(original))
    for anchor, rows in plan.items():
        destination = out / (anchor.replace(':','') + '.json')
        if not destination.exists():
            yield anchor,rows,destination
            continue
        cached = json.loads(destination.read_bytes())
        if not (cached['anchor_utc'] == anchor and cached['checkpoint_sha256'] == WEIGHT_SHA
                and cached['extractor_sha256'] in supported
                and [x['key'] for x in cached['data']] == [x['key'] for x in rows]
                and [x['etag'] for x in cached['data']] == [x['etag'] for x in rows]
                and np.isfinite(cached['features']).all() and len(cached['features']) == WIDTH):
            raise ValueError(f'Cached feature identity differs: {destination}')


def extract(job, out, plan, model, channels, scalers):
    remaining = iter(todo(plan, out))
    active = []
    with ProcessPoolExecutor(DECODERS, mp_context=get_context('spawn')) as pool:
        def replenish():
            spec = next(remaining, None)
            if spec is None:
                return
            anchor, rows, destination = spec
            mem = SharedMemory(create=True, size=int(np.prod(FRAME_SHAPE)) * 4)
            try:
                future = pool.submit(prepare,mem.name,job,rows,channels,scalers)
                active.append((anchor,destination,mem,future))
            except BaseException:
                mem.close()
                mem.unlink()
                raise

        try:
            for _ in range(DECODERS):
                replenish()
            while active:
                anchor, destination, mem, future = active[0]
                evidence, read_s = future.result()
                frame = np.ndarray(FRAME_SHAPE,dtype=np.float32,buffer=mem.buf)
                try:
                    emit(destination,anchor,evidence,read_s,model,frame)
                finally:
                    del frame
                mem.close()
                mem.unlink()
                active.pop(0)
                replenish()
        finally:
            for _,_,mem,future in active:
                if not future.cancel():
                    try:
                        future.result()
                    except BaseException:
                        pass
                mem.close()
                mem.unlink()


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--job', type=Path, required=True)
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--plan', type=Path, required=True)
    args = cli.parse_args()
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    torch.set_num_threads(4)
    if torch.cuda.device_count() != 1 or not torch.cuda.is_bf16_supported():
        raise ValueError('The native run requires one visible BF16-capable GPU.')
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    plan = json.loads(args.plan.read_bytes())
    model, channels, scalers = open_model(args.job)
    extract(args.job, out, plan, model, channels, scalers)


if __name__ == '__main__':
    main()
