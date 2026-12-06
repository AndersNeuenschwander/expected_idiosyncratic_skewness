"""Exercise forecast-regression CSV exports using synthetic training data."""
import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import polars as pl
import statsmodels.api as sm

import build_signal
import skew_lib as L


class RegressionExportTests(unittest.TestCase):
    def test_fama_macbeth_mean_and_time_series_t(self):
        b = np.array([.1, .4, -.2, .3, .5, .2])
        months = pl.date_range(dt.date(2010, 1, 1), dt.date(2010, 6, 1), "1mo", eager=True)
        coefs = pl.DataFrame({"month": months, "term": ["is"]*6,
            "coefficient": b, "estimated": [True]*6, "full_rank": [True]*6,
            "resid_definition": ["barra"]*6, "adj_r2": [.1]*6, "n_fit": [200]*6})
        dist = pl.DataFrame({"month": months, "residual_variance": [2.0]*6, "residual_mse": [2.1]*6})
        row = L.fama_macbeth_summary(coefs, dist, 3).row(0, named=True)
        reference = sm.OLS(b, np.ones((6, 1))).fit(cov_type="HAC",
            cov_kwds={"maxlags": 2, "use_correction": True})
        self.assertAlmostEqual(row["mean_coefficient"], b.mean())
        self.assertAlmostEqual(row["t_mean_iid"], b.mean()/(b.std(ddof=1)/np.sqrt(6)))
        self.assertAlmostEqual(row["t_mean_hac"], reference.tvalues[0])
        self.assertEqual(row["mean_residual_variance"], 2.0)

    def test_build_exports_match_direct_ols(self):
        rng = np.random.default_rng(123)
        n = 240
        industry = rng.integers(0, 3, n)
        size = rng.integers(0, 3, n)
        first = pl.DataFrame({
            'barrid': [f'A{i}' for i in range(n)], 'month': [dt.date(2010, 1, 1)]*n,
            'month_end': [dt.date(2010, 1, 29)]*n, 'industry': industry,
            'is': rng.normal(size=n), 'iv': rng.uniform(.01, .1, n),
            'mom': rng.normal(size=n), 'small': (size == 0).astype(float),
            'medium': (size == 1).astype(float), 'in_universe': [True]*n,
            'alive': [True]*n, 'iv_1m': [.02]*n, 'market_cap': [1.0]*n,
            'specific_risk': [.2]*n, 'predicted_beta': [1.0]*n,
            'ret': [.01]*n, 'ret_next': [.01]*n})
        x = L._design(first, 3)
        y = x @ np.arange(x.shape[1]) / 10 + rng.normal(size=n)
        second = first.with_columns(pl.lit(dt.date(2010, 2, 1)).alias('month'),
                    pl.lit(dt.date(2010, 2, 26)).alias('month_end'), pl.Series('is', y))
        panel = pl.concat([first, second])
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            panel.write_parquet(out / 'panel.parquet')
            with patch('sys.argv', ['build_signal.py', '--T', '1', '--out', directory]), \
                 patch.object(L, 'add_moments', return_value=panel):
                build_signal.main()
            coefficients = pl.read_csv(out/'regression_coefficients_T1.csv')
            residuals = pl.read_csv(out/'regression_residuals_T1.csv')
            distribution = pl.read_csv(out/'regression_residual_distribution_T1.csv')
            self.assertTrue((out/'regression_fama_macbeth_summary_T1.csv').is_file())
            self.assertTrue((out/'regression_fama_macbeth_summary_barra.csv').is_file())
            self.assertTrue((out/'coefs_T1.csv').is_file())
            self.assertTrue((out/'coefs_T1.parquet').is_file())
            self.assertTrue((out/'signal_T1.parquet').is_file())
        reference = sm.OLS(y, x, hasconst=True).fit()
        np.testing.assert_allclose(coefficients['coefficient'], reference.params, atol=1e-10)
        np.testing.assert_allclose(coefficients['t_ols'], reference.tvalues, atol=1e-10)
        np.testing.assert_allclose(coefficients['t_hc3'],
            reference.get_robustcov_results(cov_type='HC3').tvalues, atol=1e-10)
        np.testing.assert_allclose(residuals['regression_residual'], reference.resid, atol=1e-10)
        self.assertAlmostEqual(distribution['median'][0], np.median(reference.resid))
        self.assertEqual(residuals.height, n)


if __name__ == '__main__':
    unittest.main()
