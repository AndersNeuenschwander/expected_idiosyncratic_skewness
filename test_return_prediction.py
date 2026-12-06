import datetime as dt
import unittest
import numpy as np
import polars as pl
from run_return_prediction import evaluate
from return_factors import LOADING_NAMES


class ReturnPredictionTests(unittest.TestCase):
    def test_timing_membership_and_prior_only_accuracy(self):
        rng = np.random.default_rng(82)
        parts = []
        for month in pl.date_range(dt.date(2010,1,1), dt.date(2011,3,1), '1mo', eager=True):
            e = rng.normal(size=120)
            parts.append(pl.DataFrame({'month':[month]*120, 'barrid':[f'A{i:03}' for i in range(120)],
                'E_skew':e, 'ret_next':-.01*e+rng.normal(0,.005,120),
                'is':rng.normal(size=120), 'iv_1m':rng.uniform(.01,.1,120),
                'market_cap':rng.uniform(1,100,120), 'mom':rng.normal(size=120),
                'predicted_beta':rng.normal(1,.1,120)}))
        sig = pl.concat(parts)
        sig = sig.with_columns(pl.lit(.01).alias('market_return_next'),
            *[pl.Series(c, rng.normal(size=sig.height)) for c in LOADING_NAMES])
        sig = sig.with_columns((pl.col('ret_next')-pl.col('predicted_beta')*pl.col('market_return_next'))
            .alias('market_adjusted_return_next'))
        result = evaluate(sig,12)
        m = result['monthly_regressions'].filter(pl.col('model')=='skew_only').sort('formation_month')
        self.assertEqual(m['oos_n'][:12].sum(),0)
        self.assertEqual(m['oos_n'][12],120)
        # Independent one-step expanding-coefficient prediction.
        c = result['monthly_coefficients'].filter(pl.col('model')=='skew_only')
        prior = c.filter(pl.col('formation_month') < dt.date(2011,1,1))
        b0 = prior.filter(pl.col('term')=='intercept')['coefficient'].mean()
        b1 = prior.filter(pl.col('term')=='E_skew')['coefficient'].mean()
        g = sig.filter(pl.col('month')==dt.date(2011,1,1))
        error = g['market_adjusted_return_next'].to_numpy()-b0-b1*g['E_skew'].to_numpy()
        self.assertAlmostEqual(m['oos_sse'][12],float(error@error))
        first = sig.filter(pl.col('month')==dt.date(2010,1,1)).sort('E_skew','barrid')
        missing_id = first['barrid'][0]
        changed = sig.with_columns(pl.when((pl.col('month')==dt.date(2010,1,1)) &
            (pl.col('barrid')==missing_id)).then(None).otherwise(pl.col('market_adjusted_return_next')).alias('market_adjusted_return_next'))
        p = evaluate(changed,12)['monthly_portfolios'].filter(
            (pl.col('formation_month')==dt.date(2010,1,1)) & (pl.col('weighting')=='EW')).row(0,named=True)
        self.assertAlmostEqual(p['q1'],first['market_adjusted_return_next'][1:24].mean())
        self.assertAlmostEqual(p['q1_coverage'],23/24)
        self.assertEqual(m['return_month'][0],dt.date(2010,2,1))
        counts = result['monthly_regressions'].group_by('model').len()['len'].to_list()
        self.assertEqual(len(set(counts)), 1)
        self.assertEqual(set(result['monthly_regressions']['model']),
            {'skew_only', 'ff5_momentum', 'skew_ff5_momentum'})
        self.assertEqual(result['incremental_value_summary']['oos_matched_months'][0],3)


if __name__=='__main__':
    unittest.main()
