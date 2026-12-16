"""Export the fitted normalization of the five input channels and year."""
from pathlib import Path
import argparse
import json


def collect(folder, path):
    output = {}
    for yr in [1993, 1994, 1995, 1996, 2022, 2023, 2024, 2025]:
        for method in ('tree', 'tcn'):
            for view in 'WSBH':
                for seed in ([11] if method == 'tree' else [11, 37, 71]):
                    name = f'{yr}_{method}_{view}_{seed}.json'
                    doc = json.loads((folder/name).read_bytes())
                    state = {k: doc[k] for k in ('mu', 'sd')}
                    if (not all(len(x) == 5 for x in state.values()) or
                            state != output.setdefault(yr, state)):
                        raise ValueError('inconsistent annual normalization')
    path.open('x').write(json.dumps(output, indent=2, allow_nan=False, sort_keys=True)+'\n')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('fits', type=Path)
    ap.add_argument('dest', type=Path)
    args = ap.parse_args()
    collect(args.fits, args.dest)
