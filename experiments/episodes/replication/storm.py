"""Causal D2 views for fitting and forecasting. No access to test truth."""
from pathlib import Path
import hashlib
import json
import io
import calendar
import numpy as np

ROOT = Path(__file__).resolve().parent
YEARS = (1993, 1994, 1995, 1996, 2022, 2023, 2024, 2025)
VIEWS = ('W', 'S', 'B', 'H')
SEEDS = (11, 37, 71)
PIN = '249172671cb598b6c96defc61a403c46bcfe85e421dd37ff040aafd522a5bf63'
CLOCK = '872350cca5abb0d005d0ac7a9326dda10512ba5a89a6fdd620d97e6a1bc1ccb2'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_id(a):
    x = np.array(a, order='C', dtype='<f8', copy=True)
    x[np.isnan(x)] = np.nan
    return hashlib.sha256(x.tobytes()).hexdigest()


def hours(y):
    return (365+int(calendar.isleap(y)))*24


def locked(k, digest):
    path = ROOT / k
    require(sha(path) == digest, k)
    return json.loads(path.read_bytes())


def bins(folder, year, stop, training):
    path = folder / f'omni2_{year}.dat'
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == locked('years.json', PIN)[str(year)]
            and len(data) == hours(year)*328 and 0 < stop <= hours(year), 'source bytes')
    cols = [0, 1, 2, 40, 24, 23, 16, 8]
    if training:
        cols.append(38)
    raw = np.loadtxt(io.BytesIO(data[:328*stop]), usecols=cols)
    require(np.all(raw[:, 0] == year) and np.all(raw[:, 1] == np.arange(stop)//24+1)
            and np.all(raw[:, 2] == np.arange(stop)%24), 'hour grid')
    x = raw[:, 3:].copy()
    view = x[:, :5]
    view[view == [99999, 9999, 999.9, 999.9, 999.9]] = np.nan
    require(np.isfinite(x[:, 0]).all(), 'Dst inputs')
    if training:
        x[:, 5] = np.rint(x[:, 5]*0.3)/3
        require(np.all((0 <= x[:, 5]) & (x[:, 5] <= 9)), 'Kp')
    return x


def labels(raw, idx):
    active = (raw[:, 0] <= -50).astype(int)
    prefix = np.r_[0, np.cumsum(active)]
    start = np.zeros(len(raw), int)
    start[24:] = active[24:] * (prefix[24:-1] == prefix[:-25])
    count = np.r_[0, np.cumsum(start)]
    require(idx.min() >= 48 and idx.max()+6 <= len(raw), 'label range')
    return np.column_stack((raw[idx, :][:, [0, 5]], count[idx]-count[idx-24],
                            prefix[idx] > prefix[idx-24], count[idx+6]-count[idx-18]))


def summary(x):
    d = x[:, :, 0]
    require(np.isfinite(d).all() and d.shape[1] == 48, 'Dst history length')
    below = d <= -50
    cross = np.zeros_like(below)
    cross[:, 1:] = below[:, 1:] & ~below[:, :-1]
    def age(bits):
        return np.where(bits, np.arange(47, -1, -1), 48).min(1)
    return np.column_stack((d[:, -1], below[:, -1], age(below), age(cross)))


def encode(raw, view, loc, sd):
    require(view in VIEWS and raw.shape[1:] == (48, 5), 'view')
    allow = np.ones((48, 5), bool)
    if view in ('W', 'S'):
        allow[24:, 0] = False
    values = np.where(allow, raw, np.nan)
    observed = np.isfinite(values)
    scaled = np.where(observed, (values-loc)/sd, 0.)
    seq = np.concatenate((scaled, observed, np.broadcast_to(allow, values.shape)), 2)
    state = np.zeros((len(raw), 4))
    if view in ('S', 'H'):
        state = (summary(raw)-[loc[0], 0, 0, 0])/[sd[0], 1, 48, 48]
    return seq.astype('f4'), state.astype('f4')
