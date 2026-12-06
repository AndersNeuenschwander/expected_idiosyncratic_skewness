import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import polars as pl

import skew_lib as L
from active_backtest import (constraints_for,optimizer_input,optimize_snapshot,
                              rebalance_schedule,simulate_daily,simulate_interval_returns,
                              )
from build_daily_skew import VERSION,daily_features,fit_daily_snapshot,lag_anchor
from run_active_backtest import prepare_plan


class ActiveBacktestTests(unittest.TestCase):
    def test_native_optimizer_mandates_and_variance_units(self):
        date=dt.date(2015,1,5)
        data=pl.DataFrame({'date':[date]*3,'barrid':['A','B','C'],
            'alpha':[.01,-.03,.02],'predicted_beta':[.8,1.,1.2],
            'benchmark_weight':[1/3]*3,'score':[1.,-2.,1.]})
        components=np.ones((3,1)),np.array([[.04]]),np.full(3,.0009)
        active,_=optimize_snapshot(data,components,'active')
        long_only,audit=optimize_snapshot(data,components,'long_only')
        self.assertLess(active['total_weight'].min(),0)
        self.assertGreaterEqual(long_only['total_weight'].min(),-1e-7)
        self.assertLess(long_only['weight'].min(),0)  # Underweights are allowed.
        self.assertAlmostEqual(long_only['weight'].sum(),0,places=6)
        self.assertAlmostEqual(audit['active_beta'],0,places=6)
        self.assertLessEqual(audit['annualized_ex_ante_te'],.050001)
        self.assertEqual([type(c).__name__ for c in constraints_for('long_only')],
                         ['ZeroInvestment','ZeroBeta','LongOnly'])

    def test_complete_benchmark_and_alpha_sign(self):
        d=dt.date(2015,1,5)
        assets=pl.DataFrame({'date':[d]*3,'barrid':['A','B','C'],
                            'predicted_beta':[1.,1.,1.],'specific_risk':[20.,20.,20.],
                            'price':[10.,10.,10.],'russell_1000':[True]*3,'russell_2000':[False]*3})
        bench=pl.DataFrame({'date':[d]*3,'barrid':['A','B','C'],'weight':[.3,.3,.4]})
        signals=pl.DataFrame({'date':[d]*2,'barrid':['A','B'],'E_skew':[1.,-1.],'score':[-1.,1.]})
        data=optimizer_input(d,assets,bench,signals,min_scored=2)
        self.assertEqual(data.height,3)
        np.testing.assert_allclose(data['alpha'],[-.01,.01,0.])
        with self.assertRaises(ValueError):
            optimizer_input(d,assets.filter(pl.col('barrid')!='C'),bench,signals,min_scored=2)

    def test_price_and_russell_eligibility_exact_boundary(self):
        d=dt.date(2015,1,5)
        assets=pl.DataFrame({'date':[d]*4,'barrid':['A','B','C','D'],
            'predicted_beta':[1.]*4,'specific_risk':[20.]*4,'price':[4.99,5.,5.01,20.],
            'russell_1000':[True,False,False,False],'russell_2000':[False,True,True,False]})
        bench=assets.select('date','barrid').with_columns(pl.lit(1/4).alias('weight'))
        signals=assets.select('date','barrid').with_columns(pl.Series('score',[-1.,0.,1.,2.]),pl.Series('E_skew',[1.,0.,-1.,-2.]))
        data=optimizer_input(d,assets,bench,signals,min_scored=4)
        self.assertEqual(data['eligible'].to_list(),[False,False,True,False])
        np.testing.assert_allclose(data['alpha'],.05*data['score'].to_numpy()*data['idio_vol_annual'].to_numpy())

    def test_ineligible_means_zero_total_not_zero_active(self):
        d=dt.date(2015,1,5)
        data=pl.DataFrame({'date':[d]*3,'barrid':['A','B','C'],'alpha':[.01,-.03,.02],
            'predicted_beta':[.8,1.,1.2],'benchmark_weight':[1/3]*3,'score':[1.,-2.,1.],
            'eligible':[False,True,False]})
        for book in ['active','long_only']:
            weights,audit=optimize_snapshot(data,(np.ones((3,1)),np.array([[.04]]),np.full(3,.0009)),book)
            np.testing.assert_allclose(weights['total_weight'],[0.,1.,0.],atol=1e-6)
            self.assertAlmostEqual(weights['weight'][0],-1/3)
            self.assertEqual(audit['max_excluded_total_weight'],0.)

    def test_calendar_schedule_and_execution_delay(self):
        days=[dt.date(2010,1,d) for d in [4,5,7,8,11,12,14,15,19,20,21,22,25,26,28,29]]
        days += [dt.date(2010,2,d) for d in [1,2,3]]
        weekly=rebalance_schedule(days,'weekly')
        self.assertEqual(weekly['signal_date'][0],dt.date(2010,1,8))
        self.assertEqual(weekly['execution_date'][0],dt.date(2010,1,11))
        self.assertEqual(weekly['first_return_date'][0],dt.date(2010,1,12))
        monthly=rebalance_schedule(days,'monthly')
        self.assertEqual(monthly['signal_date'][0],dt.date(2010,1,29))
        self.assertEqual(monthly['execution_date'][0],dt.date(2010,2,1))
        with self.assertRaises(ValueError):
            rebalance_schedule(days,'daily',0)

    def test_drift_not_daily_rebalancing_and_no_same_day_return(self):
        days=[dt.date(2010,1,d) for d in [4,5,7,8]]
        orders=pl.DataFrame({'date':[days[0]]*2,'barrid':['A','B'],'total_weight':[.5,.5]})
        schedule=pl.DataFrame({'signal_date':[days[0]],'execution_date':[days[1]],'first_return_date':[days[2]]})
        returns=pl.DataFrame({'date':[d for d in days for _ in (0,1)],'barrid':['A','B']*4,
                             'return':[.9,0.,.8,0.,.1,0.,.1,0.]})
        bench=returns.select('date','barrid').with_columns(pl.lit(.5).alias('weight'))
        result,trades=simulate_daily(orders,schedule,returns,bench)
        total=result.filter(pl.col('portfolio')=='total').sort('date')
        self.assertEqual(total['date'].to_list(),days[2:])
        self.assertAlmostEqual(total['return'][0],.05)
        self.assertAlmostEqual(total['return'][1],(.5*1.1/1.05)*.1)
        broken=returns.with_columns(pl.when((pl.col('date')==days[3])&(pl.col('barrid')=='A'))
                                   .then(None).otherwise(pl.col('return')).alias('return'))
        result,_=simulate_daily(orders,schedule,broken,bench)
        self.assertTrue(result['return'].is_finite().all())

    def test_interval_return_compounds_assets_then_applies_start_weights(self):
        days=[dt.date(2010,1,d) for d in [4,5,6,7,8]]
        orders=pl.DataFrame({'date':[days[0],days[2]]*2,
            'barrid':['A','A','B','B'],'total_weight':[.5,.2,.5,.8]})
        schedule=pl.DataFrame({'signal_date':[days[0],days[2]],
            'execution_date':[days[1],days[3]],'first_return_date':[days[2],days[4]]})
        returns=pl.DataFrame({'date':[d for d in days for _ in ('A','B')],
            'barrid':['A','B']*len(days),
            'return':[0.,0.,0.,0.,.1,0.,.2,0.,.1,0.]})
        bench=returns.select('date','barrid').with_columns(pl.lit(.5).alias('weight'))
        result,_=simulate_interval_returns(orders,schedule,returns,bench)
        total=result.filter(pl.col('portfolio')=='total').sort('date')
        self.assertAlmostEqual(total['return'][0],.5*((1.1*1.2)-1))
        self.assertAlmostEqual(total['return'][1],.2*.1)

    def test_missing_held_returns_are_zero_daily_and_interval(self):
        days=[dt.date(2010,1,d) for d in [4,5,6,7]]
        orders=pl.DataFrame({'date':[days[0]],'barrid':['A'],'total_weight':[1.]})
        schedule=pl.DataFrame({'signal_date':[days[0]],'execution_date':[days[1]],
            'first_return_date':[days[2]]})
        returns=pl.DataFrame({'date':days,'barrid':['A']*4,'return':[.1,.1,None,.05]})
        bench=returns.select('date','barrid').with_columns(pl.lit(1.).alias('weight'))
        daily,_=simulate_daily(orders,schedule,returns,bench)
        self.assertEqual(daily.filter(pl.col('portfolio')=='total')['return'].to_list(),[0.,.05])
        interval,_=simulate_interval_returns(orders,schedule,returns,bench)
        self.assertAlmostEqual(interval.filter(pl.col('portfolio')=='total')['return'][0],.05)

    def test_daily_regression_lag_and_signal_orientation(self):
        rng=np.random.default_rng(5);n=60;date=dt.date(2015,1,5)
        lagdate=dt.date(2010,1,4)
        sizes=rng.integers(0,3,n)
        history=pl.DataFrame({'date':[lagdate]*n,'barrid':[f'A{i:03}' for i in range(n)],
            'is':rng.normal(size=n),'iv':rng.uniform(.01,.1,n),'mom':rng.normal(size=n),
            'small':(sizes==0).astype(float),'medium':(sizes==1).astype(float),
            'industry':rng.integers(0,3,n),'in_universe':[True]*n})
        beta=np.array([.2,.3,-.1,.1,.05,.4,.3,.2])
        current=history.with_columns(pl.lit(date).alias('date'),pl.Series('is',L._design(history,3)@beta))
        forbidden=history.with_columns(pl.lit(dt.date(2010,1,6)).alias('date'),pl.lit(999.).alias('is'))
        signal,audit=fit_daily_snapshot(current,pl.concat([history,forbidden]),date,3,min_obs=20)
        np.testing.assert_allclose(signal['E_skew'],L._design(current,3)@beta,atol=1e-9)
        self.assertEqual(audit['latest_lag_feature_date'],lagdate)
        self.assertEqual(audit['lag_anchor'],dt.date(2010,1,5))
        self.assertLess(signal.select(pl.corr('E_skew','score',method='spearman')).item(),-.99)
        self.assertEqual(lag_anchor(dt.date(2016,2,29)),dt.date(2011,2,28))

    def test_daily_moments_uncentered_with_paper_adjustments(self):
        dates=[dt.date(2010,1,d) for d in range(1,22)]
        e=np.arange(1,22)/100
        assets=pl.DataFrame({'date':dates,'barrid':['A']*21,'specific_return':e*100,
            'specific_risk':[20.]*21,'market_cap':[1.]*21,'predicted_beta':[1.]*21,'in_universe':[True]*21})
        industries=assets.select('date','barrid').with_columns(pl.lit(0).alias('industry'))
        momentum=pl.DataFrame({'month':[dt.date(2010,1,1)],'barrid':['A'],'mom':[.1]})
        with patch.object(L,'MIN_FRAC',.001):
            result=daily_features(assets,industries,momentum,2010).sort('date').row(-1,named=True)
        iv=np.sqrt((e**2).sum()/20)
        self.assertAlmostEqual(result['iv'],iv)
        self.assertAlmostEqual(result['is'],(e**3).sum()/19/iv**3)

    def test_six_reviewable_configurations_without_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            plans=prepare_plan(directory,Path(directory)/'signals',dt.date(2000,1,1),dt.date(2019,12,31),
                               ['daily','weekly','monthly'],['active','long_only'])
            self.assertEqual(len(plans),6)
            for row in plans:
                spec=json.loads((Path(row['results'])/'configuration.json').read_text())
                self.assertEqual(spec['target_annualized_tracking_error'],.05)
                self.assertTrue(spec['active_weights'])
                self.assertFalse((Path(row['results'])/'optimizer_weights.parquet').exists())


if __name__=='__main__':
    unittest.main()
