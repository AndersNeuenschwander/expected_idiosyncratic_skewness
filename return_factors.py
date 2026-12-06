"""Training-only local momentum, lagged factor loadings and market-adjusted targets."""
from pathlib import Path

import numpy as np
import polars as pl

import skew_lib as L

FACTOR_NAMES = ['mkt_rf', 'smb', 'hml', 'rmw', 'cma', 'mom_own']
LOADING_NAMES = [f'loading_{name}' for name in FACTOR_NAMES]


def build_momentum(panel):
    """Local 2x3 size/momentum factor, using formation-month information only.

    Skip the formation month: eleven returns t-11..t-1 predict month t+1.
    Size median and momentum 30/70 percentiles use the local eligible universe.
    Leg returns renormalize observed holdings; coverage is retained explicitly.
    """
    p = panel.sort('barrid', 'month')
    valid = pl.col('ret').is_finite() & (pl.col('ret') > -1)
    history = (p.select('barrid', 'month',
                       pl.when(valid).then(pl.col('ret').log1p()).alias('_log'),
                       valid.fill_null(False).cast(pl.Int32).alias('_valid'))
        .with_columns(pl.col('_log').rolling_sum_by('month', window_size='11mo').over('barrid').alias('_sum'),
                      pl.col('_valid').rolling_sum_by('month', window_size='11mo').over('barrid').alias('_count'))
        .select('barrid', pl.col('month').dt.offset_by('1mo'),
                pl.when(pl.col('_count') == 11).then(pl.col('_sum').exp()-1).alias('momentum_own')))
    formed = p.join(history, on=['barrid', 'month'], how='left').filter(
        pl.col('in_universe') & pl.col('alive') & pl.col('momentum_own').is_finite()
        & pl.col('market_cap').is_finite() & (pl.col('market_cap') > 0)
        & (pl.col('month').dt.offset_by('1mo') <= L.TRAIN_END))
    formed = formed.with_columns(
        (pl.col('market_cap') <= pl.col('market_cap').median().over('month')).alias('_small'),
        pl.col('momentum_own').quantile(.3).over('month').alias('_q30'),
        pl.col('momentum_own').quantile(.7).over('month').alias('_q70'))
    formed = formed.with_columns(pl.when(pl.col('momentum_own') <= pl.col('_q30')).then(pl.lit('low'))
        .when(pl.col('momentum_own') >= pl.col('_q70')).then(pl.lit('high')).otherwise(pl.lit('middle')).alias('_bucket'))
    legs = formed.group_by('month', '_small', '_bucket').agg(
        (pl.col('market_cap')*pl.col('ret_next')).filter(pl.col('ret_next').is_finite()).sum().alias('_num'),
        pl.col('market_cap').filter(pl.col('ret_next').is_finite()).sum().alias('_known_cap'),
        pl.col('market_cap').sum().alias('_cap'), pl.len().alias('n_formed'))
    legs = legs.with_columns((pl.col('_num')/pl.col('_known_cap')).alias('leg_return'),
        (pl.col('_known_cap')/pl.col('_cap')).alias('observed_weight_coverage'))
    rows = []
    for (month,), group in legs.partition_by('month', as_dict=True).items():
        used = group.filter(pl.col('_bucket') != 'middle')
        if used.height != 4 or not used['leg_return'].is_finite().all():
            continue
        high = used.filter(pl.col('_bucket') == 'high')['leg_return'].mean()
        low = used.filter(pl.col('_bucket') == 'low')['leg_return'].mean()
        rows.append({'month': month, 'mom_own': high-low,
                     'min_leg_coverage': used['observed_weight_coverage'].min()})
    if not rows:
        raise ValueError('No complete local momentum portfolios; need eleven months of history')
    factor = pl.DataFrame(rows).with_columns(pl.col('month').dt.offset_by('1mo')).sort('month')
    return factor, legs.rename({'month': 'formation_month', '_small': 'small_size', '_bucket': 'momentum_bucket'})


def monthly_ff5(daily):
    """Native daily decimal factors aggregated to monthly observations."""
    daily = daily.filter(pl.col('date').is_between(L.TRAIN_START, L.TRAIN_END))
    needed = ['mkt_rf', 'smb', 'hml', 'rmw', 'cma', 'rf']
    if not daily.select(pl.all_horizontal([pl.col(c).is_finite() for c in needed]).all()).item():
        raise ValueError('Missing/nonfinite native FF5 observations; do not silently fill factor returns')
    return (daily.group_by(pl.col('date').dt.truncate('1mo').alias('month')).agg(
        ((1+pl.col('mkt_rf')+pl.col('rf')).product()-1).alias('market_return'),
        *[((1+pl.col(c)).product()-1).alias(c) for c in needed if c != 'mkt_rf'])
        .with_columns((pl.col('market_return')-pl.col('rf')).alias('mkt_rf')).sort('month'))


def estimate_loadings(panel, factors, keys, window=36, min_months=24):
    """Trailing 36 calendar month excess-return OLS, with at least 24 months.

    The estimation window ends in the formation month, never its return month.
    """
    wanted = {b: set(g['month'].to_list()) for (b,), g in keys.partition_by('barrid', as_dict=True).items()}
    data = (panel.filter(pl.col('barrid').is_in(list(wanted))).select('month', 'barrid', 'ret')
        .join(factors.select('month', 'rf', *FACTOR_NAMES), on='month', how='left').sort('barrid', 'month'))
    rows = []
    for (barrid,), g in data.partition_by('barrid', as_dict=True).items():
        dates = g['month'].to_list()
        serial = np.array([d.year*12+d.month for d in dates])
        x = np.column_stack([np.ones(g.height), g.select(FACTOR_NAMES).to_numpy()])
        y = (g['ret']-g['rf']).to_numpy()
        finite = np.isfinite(x).all(axis=1) & np.isfinite(y)
        for i, date in enumerate(dates):
            if date not in wanted[barrid]:
                continue
            use = finite & (serial <= serial[i]) & (serial > serial[i]-window)
            if use.sum() < min_months:
                continue
            beta, _, rank, _ = np.linalg.lstsq(x[use], y[use], rcond=None)
            if rank != x.shape[1]:
                continue
            rows.append({'barrid': barrid, 'month': date,
                'loading_n_months': int(use.sum()), 'loading_window_months': window,
                'loading_first_month': dates[np.flatnonzero(use)[0]],
                'loading_last_month': dates[np.flatnonzero(use)[-1]],
                **dict(zip(LOADING_NAMES, beta[1:]))})
    if not rows:
        raise ValueError('No eligible lagged factor loadings')
    return pl.DataFrame(rows)


def attach_market_target(sig, factors):
    """Freeze native Barra beta at t; subtract beta_t times total market return t+1."""
    next_market = factors.select(pl.col('month').dt.offset_by('-1mo'),
                                 pl.col('market_return').alias('market_return_next'))
    return sig.join(next_market, on='month', how='left').with_columns(
        (pl.col('ret_next')-pl.col('predicted_beta')*pl.col('market_return_next')).alias('market_adjusted_return_next'))


def prepare_inputs(source: Path, out: Path, horizons):
    import sf_quant.data as sfd

    panel = L.read_training_parquet(source/'panel.parquet')
    signals = {h: L.read_training_parquet(source/f'signal_T{h}.parquet') for h in horizons}
    momentum, legs = build_momentum(panel)
    factors = monthly_ff5(sfd.load_fama_french(L.TRAIN_START, L.TRAIN_END)).join(momentum, on='month', how='left')
    factors.write_csv(out/'factors_monthly.csv')
    legs.write_csv(out/'momentum_portfolio_legs.csv')
    keys = pl.concat([s.select('month', 'barrid') for s in signals.values()]).unique()
    print('Estimating trailing FF5 + local momentum loadings', flush=True)
    loadings = estimate_loadings(panel, factors, keys)
    loadings.write_parquet(out/'factor_loadings.parquet')
    print(f'Estimated loadings for {loadings.height:,} stock-months', flush=True)
    return {h: attach_market_target(s, factors).join(loadings, on=['month', 'barrid'], how='left')
            for h, s in signals.items()}, factors
