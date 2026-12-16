"""Replace these functions. The example uses only the fitting years and no library."""
from math import fsum


def fit(training):
    x, y = [], []
    for row in training:
        if row['kp_thirds']:
            p = float(row['native'])
            b = int(int(row['kp_thirds']) >= 15)
            x.append(b-p)
            y.append(int(row['kp_ge_5'])-p)
    xx = fsum(d*d for d in x)
    return max(0., min(1., fsum(d*e for d, e in zip(x, y))/xx)) if xx else 0.


def predict(row, fitted):
    p = float(row['native'])
    if row['kp_thirds']:
        p = (1-fitted)*p + fitted*int(int(row['kp_thirds']) >= 15)
    return p
