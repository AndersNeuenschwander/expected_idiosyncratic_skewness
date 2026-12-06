"""Check paper moment formulas against direct daily calculations."""
import datetime as dt
import unittest
import numpy as np
import polars as pl
import skew_lib as L


class ResidualMomentTests(unittest.TestCase):
    def test_barra_nonzero_mean_is_not_removed(self):
        e = np.linspace(0.001, 0.04, 21)
        panel = pl.DataFrame({"barrid": ["A"], "month": [dt.date(2000, 1, 1)],
            "n": [len(e)], "s1": [e.sum()], "s2": [(e**2).sum()], "s3": [(e**3).sum()],
            "n_ret": [len(e)], "log_ret": [0.0], "market_cap": [1.0],
            "in_universe": [True], "alive": [True]})
        result = L.add_moments(panel, 1).row(0, named=True)
        iv = np.sqrt((e**2).sum() / (len(e)-1))
        self.assertAlmostEqual(result["iv"], iv)
        self.assertAlmostEqual(result["iv_1m"], iv)
        self.assertAlmostEqual(result["is"], (e**3).sum()/(len(e)-2)/iv**3)

    def test_ff3_matches_direct_ols_with_adjustments(self):
        rng = np.random.default_rng(42)
        x = np.column_stack([np.ones(100), rng.normal(size=(100, 3))])
        y = x @ np.array([0.1, 0.2, 0.3, 0.4]) + rng.normal(size=100)**2
        z = np.column_stack([y, x])
        sums = np.array([[np.prod(z[:, [i,j,k]], axis=1).sum() for i,j,k in L._MONO]])
        iv, skew = L.ff3_resid_moments(sums, 15)
        e = y - x @ np.linalg.lstsq(x, y, rcond=None)[0]
        expected_iv = np.sqrt((e**2).sum()/99)
        self.assertAlmostEqual(iv[0], expected_iv)
        self.assertAlmostEqual(skew[0], (e**3).sum()/98/expected_iv**3)


if __name__ == "__main__":
    unittest.main()
