import datetime as dt
import unittest

import numpy as np
import polars as pl

from return_factors import (FACTOR_NAMES, LOADING_NAMES, attach_market_target,
                            build_momentum, estimate_loadings, monthly_ff5)


class ReturnFactorTests(unittest.TestCase):
    def test_market_total_return_and_native_beta_alignment(self):
        daily = pl.DataFrame({'date': [dt.date(2010,2,1), dt.date(2010,2,2)],
            'mkt_rf': [.01,.02], 'rf':[.001,.002],
            **{c:[0.0,0.0] for c in ['smb','hml','rmw','cma']}})
        ff = monthly_ff5(daily)
        market = 1.011*1.022-1
        self.assertAlmostEqual(ff['market_return'][0], market)
        sig = pl.DataFrame({'month':[dt.date(2010,1,1)], 'ret_next':[.05], 'predicted_beta':[1.5]})
        adjusted = attach_market_target(sig,ff)
        self.assertAlmostEqual(adjusted['market_adjusted_return_next'][0], .05-1.5*market)

    def test_loadings_use_only_formation_month_and_earlier(self):
        rng = np.random.default_rng(17)
        dates = pl.date_range(dt.date(2000,1,1),dt.date(2003,12,1),'1mo',eager=True)
        x = rng.normal(0,.03,(len(dates),6))
        beta = np.arange(1,7)/10
        factors = pl.DataFrame({'month':dates, 'rf':[.001]*len(dates),
            **{c:x[:,j] for j,c in enumerate(FACTOR_NAMES)}})
        panel = pl.DataFrame({'month':dates, 'barrid':['A']*len(dates), 'ret':x@beta+.001})
        keys = pl.DataFrame({'month':[dt.date(2002,12,1)],'barrid':['A']})
        result = estimate_loadings(panel,factors,keys)
        np.testing.assert_allclose(result.select(LOADING_NAMES).to_numpy()[0],beta,atol=1e-10)
        altered = panel.with_columns(pl.when(pl.col('month')>dt.date(2002,12,1))
            .then(pl.lit(999.0)).otherwise(pl.col('ret')).alias('ret'))
        new = estimate_loadings(altered,factors,keys)
        np.testing.assert_allclose(new.select(LOADING_NAMES).to_numpy(),result.select(LOADING_NAMES).to_numpy())
        self.assertEqual(result['loading_last_month'][0],dt.date(2002,12,1))

    def test_local_momentum_formation_ignores_next_month_returns(self):
        rng = np.random.default_rng(27)
        parts = []
        dates = pl.date_range(dt.date(2000,1,1),dt.date(2002,12,1),'1mo',eager=True)
        for date in dates:
            parts.append(pl.DataFrame({'month':[date]*100,'barrid':[f'A{i}' for i in range(100)],
                'ret':rng.normal(0,.04,100), 'ret_next':rng.normal(0,.04,100),
                'market_cap':np.arange(1,101,dtype=float), 'in_universe':[True]*100,'alive':[True]*100}))
        panel = pl.concat(parts)
        factor,legs = build_momentum(panel)
        formation=dt.date(2001,6,1)
        changed = panel.with_columns(pl.when(pl.col('month')==formation).then(pl.lit(9.0))
                                     .otherwise(pl.col('ret_next')).alias('ret_next'))
        _, newlegs = build_momentum(changed)
        columns=['small_size','momentum_bucket','n_formed','_cap']
        before=legs.filter(pl.col('formation_month')==formation).select(columns).sort(columns[:2])
        after=newlegs.filter(pl.col('formation_month')==formation).select(columns).sort(columns[:2])
        self.assertTrue(before.equals(after))
        self.assertEqual(factor['month'].min(),dt.date(2001,1,1))
        # For a given June formation, changing June returns cannot change its
        # momentum/size assignments because June is skipped.
        changed_current = panel.with_columns(pl.when(pl.col('month')==formation).then(pl.lit(7.0))
                                             .otherwise(pl.col('ret')).alias('ret'))
        _, currentlegs=build_momentum(changed_current)
        current=currentlegs.filter(pl.col('formation_month')==formation).select(columns).sort(columns[:2])
        self.assertTrue(before.equals(current))


if __name__ == '__main__':
    unittest.main()
