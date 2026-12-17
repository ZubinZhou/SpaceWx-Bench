"""Small timing, missingness and scoring examples for the focal D2 replay, no fitting."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import refit_coverage as r
import numpy as np


def examples():
    z = np.arange(240*6,dtype=float).reshape(240,6)
    times = np.array([120,141])
    values = r.inputs(z,times)
    for j,t in enumerate(times):
        np.testing.assert_equal(values[j],z[t-97:t-25,:5].T)
        perturbed = z.copy()
        perturbed[t-25:,:]=np.nan
        np.testing.assert_equal(r.inputs(perturbed,times[j:j+1])[0],values[j])
        # Last bin ends just an hour before the updated issue.
        perturbed[t-26,0] = np.nan
        a = r.inputs(perturbed,times[j:j+1])
        if np.isnan(r.design(a,r.ARMS[0])).sum()!=1 or np.isnan(r.design(a,r.ARMS[1])).any():
            raise ValueError("Withheld D")
        perturbed[t-26,1]=np.nan
        a = r.inputs(perturbed,times[j:j+1])
        if np.isnan(r.design(a,r.ARMS[0])).sum()!=1 or np.isnan(r.design(a,r.ARMS[1])).sum()!=1:
            raise ValueError("Withheld W")
    t=120
    for prior,gap,expected in ((-24,0,(1,1)),(-24,24,(0,1)),(-24,25,(1,1)),
                               (-1,24,(0,1)),(-1,25,(1,1)),(-25,0,(0,0)),(0,0,(0,0))):
        mat=np.zeros((180,6))
        mat[t+prior,0]=-50
        if gap:
            mat[t+prior-gap,0]=-90
        np.testing.assert_equal(r.outcomes(mat,np.array([t]))[0,2:],expected)
    for yr in range(1975,2027):
        tr,cut,te = r.keys(yr)
        if not (tr[-1]+4<cut<=tr[-1]+7 and cut<te[0]-72 and
                tr[0]-97>=0 and (np.diff(te)==3).all() and
                te[-1]+3==(r.hour(2026,10) if yr==2026 else r.hour(yr+1))):
            raise ValueError("Annual clock")
    for bad in (-1,0,40,96,300):
        try:
            r.inputs(z,np.array([bad]))
        except ValueError:
            continue
        raise ValueError("Invalid key")
    print("Checked 52 annual clocks, both views, late and missing inputs, seven label boundaries and five invalid keys.")


if __name__=="__main__":
    examples()
