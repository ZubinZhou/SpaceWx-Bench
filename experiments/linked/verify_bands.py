"""Second statistical implementation using sampled indices and sorted pivots."""
import numpy as np
from collections import defaultdict


def draw_indices(seed, year, blocks, length):
    k = (blocks+(length == 56))//(length//28)
    return np.random.default_rng(10000*(seed+length)+int(year)).integers(0, k, (10000, k))


def resample(arr, indices, length):
    periods = (len(arr)+int(length == 56))//(length//28)
    a = np.zeros((periods, *arr.shape[1:]))
    np.add.at(a, np.arange(len(arr))//(length//28), arr)
    out = np.zeros((len(indices)+1, *arr.shape[1:]))
    out[0] = a.sum(axis=0)
    for j in range(indices.shape[1]):
        out[1:] += a[indices[:, j]]
    return out


def validate(samples, csv):
    criticals = {(x['family'], int(x['span'])): x for x in csv}
    assert set(samples) == set(criticals)
    checked = 0
    for (name, length), series in samples.items():
        points = np.array([x[1] for x in series])
        center = points[:, :1]
        raw = points[:, 1:]
        mask = np.isfinite(raw).all(0)
        boots = raw[:, mask]
        sd = np.sqrt(((boots-boots.mean(1, keepdims=True))**2).sum(1)/(boots.shape[1]-1))
        z = np.sort((np.abs(boots-center)/sd[:, None]).max(0))
        j = .95*(len(z)-1)
        q = z[int(j)]+(j-int(j))*(z[int(j)+1]-z[int(j)])
        desc = criticals[name, length]
        assert int(desc['complete']) == len(z) and int(desc['draws']) == 10000
        assert len(points) == int(desc['size']) and abs(q-float(desc['critical'])) < 6e-9
        for (row, values), radius in zip(series, q*sd):
            assert abs(float(row['gain'])-values[0]) < 6e-9
            assert abs(float(row[f'lo{length}'])-values[0]+radius) < 6e-9
            assert abs(float(row[f'hi{length}'])-values[0]-radius) < 6e-9
            checked += 1
    return checked
