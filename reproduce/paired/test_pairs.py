"""Synthetic consistency and rejection checks, no training or provider calls."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pairs
import numpy as np


def reject(func):
    try:
        func()
    except ValueError:
        return
    raise AssertionError("Bad data accepted")


def test():
    # An exact tie does not predict the value of a second input.
    x = pairs.differences(np.array([[20.,13.,13.,9.],[20.,13.,13.,13.],[20.,13.,13.,20.]]))
    np.testing.assert_equal(x[:,-1],[0,0,0])
    np.testing.assert_equal(x[:,2],[-4,0,7])
    np.testing.assert_equal(x[:,4],[3,7,14])
    # Two observed predictors and one shared fallback. The unverified roster is disallowed.
    n = np.array([[2],[1]])
    s = np.array([[[8.,2.,2.,0.]],[[1.,1.,1.,1.]]])
    def estimate(m,z):
        return pairs.average(m,z,np.ones((1,2)),np.ones(1,bool),np.array([1.]))
    count,risk = estimate(n,s)
    np.testing.assert_equal(count,[[3.]])
    np.testing.assert_allclose(risk[0,0],np.sqrt([3.,1.,1.,1/3]))
    reject(lambda:estimate(np.zeros_like(n),s))
    reject(lambda:estimate(np.zeros_like(n),np.zeros_like(s)))
    reject(lambda:estimate(n,-s))
    reject(lambda:estimate(n,s*np.nan))
    reject(lambda:estimate(n+0.5,s))
    reject(lambda:estimate(n,s[:,:,:3]))
    # A missing arm in a single draw must not silently disappear.
    reject(lambda:pairs.average(n,s,np.zeros((1,2)),np.ones(1,bool),np.ones(1)))
    np.testing.assert_allclose(pairs.differences(risk[..., [0,2,1,3]])[...,4],
                               pairs.differences(risk)[...,4])
    print("Checked tie, order, pooled RMSE and seven invalid arrays.")


if __name__=="__main__":
    test()
