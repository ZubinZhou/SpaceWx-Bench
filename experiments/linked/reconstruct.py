"""Independent fit audit. Does not import the fit, preprocessing or scoring path."""
import argparse
import calendar
import datetime as dt
import hashlib
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
YEARS = [1993, 1994, 1995, 1996, 2022, 2023, 2024, 2025]


def check(flag, msg):
    if not flag:
        raise ValueError(msg)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(x):
    return hashlib.sha256(np.asarray(x, dtype='<f8').tobytes()).hexdigest()


def hours(y):
    return 24*(365+calendar.isleap(y))


def load_year(folder, year, n):
    raw = folder / ('omni2_%04d.dat' % year)
    lock = HERE/'years.json'
    check(sha(lock) == '249172671cb598b6c96defc61a403c46bcfe85e421dd37ff040aafd522a5bf63'
          and sha(raw) == json.loads(lock.read_bytes())[str(year)], 'vintage')
    out = np.empty((n, 6))
    with raw.open('rb') as f:
        for i in range(n):
            fields = f.readline().split()
            check(tuple(map(int, fields[:3])) == (year, i//24+1, i%24), 'hour')
            out[i] = [float(fields[j]) for j in (40, 24, 23, 16, 8, 38)]
    check(out[:, 0].max() < 99999, 'Dst not available')
    for j, fill in enumerate((9999, 999.9, 999.9, 999.9), 1):
        out[out[:, j] == fill, j] = np.nan
    return out


def history(cache, y):
    cut = dt.date(y-1, 12, 5)
    data = np.concatenate([load_year(cache, yr, min(hours(yr), (cut-dt.date(yr, 1, 1)).days*24))
                           for yr in range(y-12, y)])
    ii = np.arange(hours(y-12)+72, len(data), 3)
    ii = ii[ii+5+2 < len(data)]
    check(ii[-1]+7 < len(data) <= ii[-1]+10, 'embargo')
    window = np.lib.stride_tricks.sliding_window_view
    raw = window(data[:, :5], 48, axis=0)[ii-73].transpose(0, 2, 1).copy(order='C')
    d = data[:, 0]
    event = (window(d, 25)[:, :-1].min(1) > -50) & (d[24:] <= -50)
    entry = window(event, 24).any(1)
    labels = np.vstack([entry[ii-48], window(d, 24).min(1)[ii-24] <= -50,
                        entry[ii-42]]).T.astype(float)
    target = np.arange(72, hours(y), 3)
    last = load_year(cache, y-1, hours(y-1))[-1]
    now = load_year(cache, y, target[-1]-25)
    test = window(np.vstack([last, now])[:, :5], 48, axis=0)[::3].transpose(0, 2, 1)
    check(len(test) == len(target) and np.all(target-73+47+2 == target-24), 'visibility')
    clock = json.loads((HERE/'clocks.json').read_bytes())[str(y)]
    check(len(ii)+1 == clock['n_fit'] and len(test) == clock['n_test'], 'grid')
    return raw, labels, test


def recency(x):
    z = x[:, :, 0]
    active = z <= -50
    last = np.full(len(z), 48)
    down = last.copy()
    for k in range(48):
        last[active[:, k]] = 47-k
        if k:
            down[active[:, k] & ~active[:, k-1]] = 47-k
    return np.stack([z[:, -1], active[:, -1], last, down], 1)


def features(x, letter, loc, sd):
    zz = np.zeros((len(x), 48, 15), dtype=np.float32)
    zz[:, :, :5] = np.nan_to_num((x-loc)/sd)
    zz[:, :, 5:10] = ~np.isnan(x)
    zz[:, :, 10:] = 1
    if letter not in 'BH':
        zz[:, 24:, ::5] = 0
    s = np.zeros((len(x), 4), dtype='f4')
    if letter in 'SH':
        t = recency(x)
        s[:, 0] = (t[:, 0]-loc[0])/sd[0]
        s[:, 1] = t[:, 1]
        s[:, 2:] = t[:, 2:]/48
    return zz, s


def empirical(train, target, test):
    def groups(x):
        z = recency(x)
        bins = [np.digitize(z[:, i], cuts, right=True) for i, cuts in
                ((0, [-100, -75, -50, -40, -30, -20, -10, 0, 10]),
                 (2, [0, 3, 6, 12, 23, 35, 47]), (3, [5, 23, 47]))]
        return np.array([100*bins[0][i]+10*bins[1][i]+bins[2][i] for i in range(len(x))])
    group, idx = groups(train), groups(test)
    pred = np.empty((len(idx), 3))
    for name in set(idx):
        a = target[group == name]
        pred[idx == name] = (a.sum(0)+32*target.mean(0))/(len(a)+32)
    return pred


def conv(weights, tx):
    import torch
    from torch.nn import functional as F
    torch.set_num_threads(1)
    p = {k: torch.tensor(weights[k]) for k in weights if k != 'p'}
    x, state = map(torch.tensor, tx)
    def norm(x, key):
        return F.layer_norm(x, (32,), p[key+'.weight'], p[key+'.bias'])
    scores = []
    for a, b in zip(x.split(250), state.split(250)):
        r = F.linear(F.pad(a, (0, 0, 24, 0)), p['embed.weight'], p['embed.bias'])
        for i in range(6):
            key = 'blocks.%d.' % i
            z = norm(r, key+'norm').transpose(1, 2)
            kernel = p[key+'map.weight'].reshape(32, 3, 32).transpose(1, 2)
            val = F.conv1d(F.pad(z, (2**(i+1), 0)), kernel, p[key+'map.bias'], dilation=2**i)
            r = r + F.gelu(val.transpose(1, 2))
        joint = torch.cat([norm(r[:, -1], 'norm'), b], 1)
        scores.append(torch.sigmoid(joint @ p['head.weight'].T + p['head.bias'])[:, 2:])
    return torch.cat(scores).numpy().astype(float)


def refit(tx, x, y):
    from sklearn.ensemble import HistGradientBoostingClassifier
    def to_matrix(pair):
        a, b = pair
        return np.concatenate([a.reshape(-1, 720), b], 1)
    m, query = to_matrix(x), to_matrix(tx)
    scores = []
    for j in range(3):
        c = HistGradientBoostingClassifier(learning_rate=.08, max_leaf_nodes=15,
            l2_regularization=1, random_state=11, early_stopping=False, max_iter=100)
        c.fit(m, y[:, j])
        scores.append(c.predict_proba(query)[:, 1])
    return np.stack(scores, axis=1)


def audit(args, year):
    folder = args.inputs
    train, y, test = history(args.cache, year)
    loc = np.nanmean(train, axis=(0, 1))
    sd = np.nanstd(train, axis=(0, 1))
    identity = {k: sha(HERE/k) for k in ('fit.py', 'storm.py', 'DESIGN.md', 'CONTROLS.md',
                                         'years.json', 'clocks.json')}
    out = dict(rows=len(test), fit=len(train), checks={})
    if args.model == 'tree':
        with np.load(folder/f'{year}_P.npz', allow_pickle=False) as f:
            check(np.array_equal(f['p'], empirical(train, y, test)), 'empirical')
        out['checks'][str(year)+'_P'] = 0.
    for letter in 'WSBH':
        tx = features(test, letter, loc, sd)
        for seed in ((11, 37, 71) if args.model == 'tcn' else (11,)):
            key = f'{year}_{args.model}_{letter}_{seed}'
            meta = json.loads((folder/(key+'.json')).read_bytes())
            path = folder/(key+'.npz')
            check(meta['code'] == identity and sha(path) == meta['bundle']
                  and meta['train'] == len(train) and meta['test'] == len(test)
                  and (meta['year'], meta['model'], meta['view'], meta['seed']) ==
                  (year, args.model, letter, seed), 'fit receipt')
            check(np.allclose(loc, meta['mu'], rtol=0, atol=1e-10)
                  and np.allclose(sd, meta['sd'], rtol=0, atol=1e-10), 'training moments')
            with np.load(path, allow_pickle=False) as f:
                truth = f['p']
                check(meta['predictions'] == digest(truth) and truth.shape == (len(test), 3)
                      and np.all((0 <= truth) & (truth <= 1)), 'issued probabilities')
                if args.model == 'tcn':
                    rng = np.random.default_rng(seed)
                    check(meta['steps'] == 384 and len(meta['losses']) == 12 and
                          np.isfinite(meta['losses']).all() and
                          meta['parameters'] == sum(f[k].size for k in f if k != 'p') and
                          meta['orders'] == [digest(rng.permutation(len(y))) for _ in range(12)],
                          'network training')
                    pred = conv(f, tx)
                else:
                    check(meta['steps'] == 300, 'tree training')
                    pred = refit(tx, features(train, letter, loc, sd), y)
            error = float(np.abs(pred-truth).max())
            print(key, error, flush=True)
            check(error <= (3e-5 if args.model == 'tcn' else 1e-12), 'CPU disagreement')
            out['checks'][key] = error
    target = args.out / f'{year}_{args.model}.json'
    args.out.mkdir(exist_ok=True, parents=True)
    target.open('x').write(json.dumps(out, sort_keys=True, allow_nan=False)+'\n')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ['cache', 'inputs', 'out']:
        ap.add_argument(k, type=Path)
    ap.add_argument('model', choices=['tcn', 'tree'])
    ap.add_argument('years', type=int, nargs='+', choices=YEARS)
    cfg = ap.parse_args()
    for yr in cfg.years:
        audit(cfg, yr)
