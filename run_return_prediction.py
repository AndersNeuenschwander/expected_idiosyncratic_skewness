"""Beta-adjusted next-month return tests with FF5 and locally constructed momentum."""
import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl
import statsmodels.api as sm

import skew_lib as L
from return_factors import LOADING_NAMES, FACTOR_NAMES, prepare_inputs


def mean_test(values, lags):
    a = np.asarray(values, dtype=float)
    a = a[np.isfinite(a)]
    if len(a) < 2:
        return float(a.mean()) if len(a) else None, None, None
    fit = sm.OLS(a, np.ones((len(a), 1))).fit(cov_type='HAC',
        cov_kwds={'maxlags': min(lags, len(a)-1), 'use_correction': True})
    se = a.std(ddof=1)/np.sqrt(len(a))
    return float(a.mean()), float(a.mean()/se) if se > 0 else None, float(fit.tvalues[0])


def evaluate(sig, horizon, min_obs=100, min_history=12):
    # Ret_next was explicitly joined by calendar month in build_panel, not row shift.
    sig = sig.filter(pl.col('month').dt.offset_by('1mo') <= L.TRAIN_END)
    monthly, coefficients, ports = [], [], []
    target = 'market_adjusted_return_next'
    required = ['E_skew', 'predicted_beta', *LOADING_NAMES]
    missing = [c for c in [target, *required] if c not in sig.columns]
    if missing:
        raise ValueError(f'Prepare market-adjusted targets and time-t factor loadings first: {missing}')
    # Same formation-date sample for all nested model comparisons.
    sig = sig.filter(pl.all_horizontal([pl.col(c).is_finite() for c in required]))
    models = {'skew_only': ['E_skew'], 'ff5_momentum': LOADING_NAMES,
              'skew_ff5_momentum': ['E_skew', *LOADING_NAMES]}
    usable_months = []
    for (month,), g in sig.partition_by('month', as_dict=True).items():
        observed = g.filter(pl.col(target).is_finite())
        x = np.column_stack([np.ones(observed.height), observed.select(['E_skew', *LOADING_NAMES]).to_numpy()])
        if observed.height >= min_obs and np.linalg.matrix_rank(x) == x.shape[1]:
            usable_months.append(month)
    regression_sig = sig.filter(pl.col('month').is_in(usable_months))
    for model, features in models.items():
        history, history_means = [], []
        for (month,), g in sorted(regression_sig.partition_by('month', as_dict=True).items()):
            # Eligibility and quintile assignment never depend on future returns.
            eligible = g.filter(pl.all_horizontal([pl.col(c).is_finite() for c in features]))
            observed = eligible.filter(pl.col(target).is_finite())
            if observed.height < min_obs:
                continue
            x = np.column_stack([np.ones(observed.height), observed.select(features).to_numpy()])
            y = observed[target].to_numpy()
            if np.linalg.matrix_rank(x) < x.shape[1]:
                continue
            fit = sm.OLS(y, x, hasconst=True).fit()
            row = {'horizon_months': horizon, 'model': model, 'formation_month': month,
                'return_month': month.replace(day=1), 'n_fit': len(y),
                'n_eligible': eligible.height, 'return_coverage': len(y)/eligible.height,
                'adj_r2': float(fit.rsquared_adj), 'residual_variance': float(fit.resid.var(ddof=1)),
                'residual_mse': float(fit.mse_resid),
                'rank_ic': observed.select(pl.corr('E_skew', target, method='spearman')).item(),
                'oos_sse': None, 'baseline_sse': None, 'oos_abs_error': None, 'oos_n': 0}
            # Mean of past cross-sectional coefficients only. Earlier formation
            # months' return outcomes are available by this formation month-end.
            if len(history) >= min_history:
                previous = np.mean(history, axis=0)
                error = y - x @ previous
                row.update(oos_sse=float(error @ error),
                    baseline_sse=float(np.sum((y-np.mean(history_means))**2)),
                    oos_abs_error=float(np.abs(error).sum()), oos_n=len(y))
            monthly.append(row)
            coefficients.extend({'horizon_months': horizon, 'model': model,
                'formation_month': month, 'term': name, 'coefficient': float(value)}
                for name, value in zip(['intercept', *features], fit.params))
            history.append(fit.params)
            history_means.append(float(y.mean()))
    # Independent formation universe for performance: positive cap and known signal.
    for (month,), g in sorted(sig.partition_by('month', as_dict=True).items()):
        g = g.filter(pl.col('E_skew').is_finite() & pl.col('market_cap').is_finite()
                     & (pl.col('market_cap') > 0)).sort('E_skew', 'barrid')
        if g.height < 5:
            continue
        g = g.with_row_index('_rank').with_columns((pl.col('_rank')*5//g.height+1).alias('q'))
        for weighting in ('EW', 'VW'):
            row = {'horizon_months': horizon, 'formation_month': month, 'weighting': weighting}
            for q in range(1, 6):
                group = g.filter(pl.col('q') == q)
                weights = np.ones(group.height) if weighting == 'EW' else group['market_cap'].to_numpy()
                returns = group[target].to_numpy()
                known = np.isfinite(returns)
                coverage = float(weights[known].sum()/weights.sum())
                row[f'q{q}'] = float(weights[known] @ returns[known]/weights[known].sum()) if known.any() else None
                row[f'q{q}_coverage'] = coverage
            row['spread'] = row['q1']-row['q5'] if row['q1'] is not None and row['q5'] is not None else None
            ports.append(row)
    if not monthly:
        raise ValueError(f'No eligible market-adjusted return regressions for T={horizon}')
    m = pl.DataFrame(monthly).with_columns(pl.col('formation_month').dt.offset_by('1mo').alias('return_month'))
    c = pl.DataFrame(coefficients)
    p = pl.DataFrame(ports).with_columns(pl.col('formation_month').dt.offset_by('1mo').alias('return_month'))
    summary = []
    for (model, term), g in c.partition_by('model', 'term', as_dict=True).items():
        a, ti, th = mean_test(g.sort('formation_month')['coefficient'], horizon-1)
        fitrows = m.filter(pl.col('model') == model)
        summary.append({'horizon_months': horizon, 'model': model, 'term': term,
            'months': g.height, 'mean_coefficient': a, 't_mean_iid': ti, 't_mean_hac': th,
            'hac_lags': min(horizon-1, g.height-1),
            'mean_adj_r2': fitrows['adj_r2'].mean(),
            'mean_residual_variance': fitrows['residual_variance'].mean(),
            'mean_residual_mse': fitrows['residual_mse'].mean()})
    accuracy = []
    for (model,), g in m.partition_by('model', as_dict=True).items():
        ic, ti, th = mean_test(g['rank_ic'], horizon-1)
        n = g['oos_n'].sum()
        baseline = g['baseline_sse'].sum()
        accuracy.append({'horizon_months': horizon, 'model': model, 'months': g.height,
            'first_return_month': g['return_month'].min(), 'last_return_month': g['return_month'].max(),
            'mean_rank_ic_expected_skew': ic, 'rank_ic_t_iid': ti, 'rank_ic_t_hac': th,
            'mean_return_coverage': g['return_coverage'].mean(), 'oos_observations': n,
            'oos_rmse': float(np.sqrt(g['oos_sse'].sum()/n)) if n else None,
            'oos_mae': float(g['oos_abs_error'].sum()/n) if n else None,
            'oos_r2_vs_historical_mean': 1-g['oos_sse'].sum()/baseline if baseline else None})
    performance = []
    for (weighting,), g in p.partition_by('weighting', as_dict=True).items():
        for series in ['q1', 'q2', 'q3', 'q4', 'q5', 'spread']:
            a, ti, th = mean_test(g[series], horizon-1)
            r = g[series].drop_nulls().to_numpy()
            performance.append({'horizon_months': horizon, 'weighting': weighting, 'portfolio': series,
                'months': len(r), 'mean_monthly_return': a, 't_mean_iid': ti, 't_mean_hac': th,
                'annualized_mean_return': a*12, 'annualized_volatility': float(r.std(ddof=1)*np.sqrt(12)),
                'annualized_mean_vol_ratio': float(r.mean()/r.std(ddof=1)*np.sqrt(12)),
                'mean_observed_weight_coverage': g.select(pl.min_horizontal('q1_coverage', 'q5_coverage').mean()).item()
                     if series == 'spread' else g[f'{series}_coverage'].mean()})
    # Matched rows/months isolate incremental value of skewness beyond FF5+momentum.
    base = m.filter(pl.col('model') == 'ff5_momentum')
    full = m.filter(pl.col('model') == 'skew_ff5_momentum')
    paired = full.join(base, on='formation_month', suffix='_base').sort('formation_month')
    delta_r2, _, delta_t = mean_test(paired['adj_r2']-paired['adj_r2_base'], horizon-1)
    oos = paired.filter(pl.col('oos_n') > 0)
    denom = oos['oos_sse_base'].sum()
    incremental = pl.DataFrame([{'horizon_months': horizon, 'matched_months': paired.height,
        'mean_incremental_adj_r2': delta_r2, 'incremental_adj_r2_t_hac': delta_t,
        'oos_matched_months': oos.height,
        'oos_r2_gain_vs_ff5_momentum': 1-oos['oos_sse'].sum()/denom if denom > 0 else None,
        'oos_rmse_ff5_momentum': float(np.sqrt(denom/oos['oos_n'].sum())) if oos.height else None,
        'oos_rmse_with_skew': float(np.sqrt(oos['oos_sse'].sum()/oos['oos_n'].sum())) if oos.height else None}])
    return {'monthly_regressions': m, 'monthly_coefficients': c, 'monthly_portfolios': p,
            'fama_macbeth_summary': pl.DataFrame(summary), 'accuracy_summary': pl.DataFrame(accuracy),
            'performance_summary': pl.DataFrame(performance), 'incremental_value_summary': incremental}


def factor_alpha_summary(portfolios, factors, horizon):
    """Contemporaneous factor attribution of beta-adjusted portfolio returns."""
    data = portfolios.join(factors, left_on='return_month', right_on='month', how='inner')
    rows = []
    for (weighting,), g in data.partition_by('weighting', as_dict=True).items():
        g = g.sort('return_month')
        for portfolio in ['q1', 'q2', 'q3', 'q4', 'q5', 'spread']:
            observed = g.filter(pl.all_horizontal([pl.col(c).is_finite() for c in [portfolio, *FACTOR_NAMES]]))
            if observed.height <= 7:
                continue
            x = np.column_stack([np.ones(observed.height), observed.select(FACTOR_NAMES).to_numpy()])
            fit = sm.OLS(observed[portfolio].to_numpy(), x, hasconst=True).fit(
                cov_type='HAC', cov_kwds={'maxlags': min(horizon-1, observed.height-1), 'use_correction': True})
            rows.append({'horizon_months': horizon, 'weighting': weighting, 'portfolio': portfolio,
                'months': observed.height, 'ff5_own_momentum_alpha': float(fit.params[0]),
                'alpha_t_hac': float(fit.tvalues[0]), 'adj_r2': float(fit.rsquared_adj)})
    return pl.DataFrame(rows)


def run(horizons, source, out):
    source, out = Path(source), Path(out)
    if out.resolve() == source.resolve():
        raise ValueError('Output must differ from first-stage input directory')
    out.mkdir(parents=True, exist_ok=True)
    (out/'specification.json').write_text(json.dumps({
        'target': 'ret_next - predicted_beta_t * market_return_next',
        'market_return': 'compound native daily (1 + mkt_rf + rf), minus 1',
        'factor_controls': LOADING_NAMES, 'loading_window_months': 36,
        'loading_min_observations': 24, 'loading_last_observation': 'formation month t',
        'momentum': 'local size-median x global momentum30/70, six VW portfolios; winners-minus-losers',
        'momentum_signal': 'eleven returns t-11..t-1, skipping formation month t',
        'source_input': str(source.resolve()), 'horizons': horizons,
        'training_start': str(L.TRAIN_START), 'training_end': str(L.TRAIN_END),
        'model_comparison': 'identical eligible stock-month observations across the three nested models',
    }, indent=2)+'\n')
    signals, factors = prepare_inputs(source, out, horizons)
    combined = {}
    for horizon in horizons:
        tables = evaluate(signals[horizon], horizon)
        tables['factor_alpha_summary'] = factor_alpha_summary(tables['monthly_portfolios'], factors, horizon)
        for name, table in tables.items():
            table = table.with_columns(pl.lit('ret_next - predicted_beta_t * market_return_next').alias('return_target'),
                                       pl.lit('local_size_2x3_momentum').alias('momentum_factor'))
            table.write_csv(out/f'{name}_T{horizon}.csv')
            if name.endswith('summary'):
                combined.setdefault(name, []).append(table)
        print(f'T{horizon}: {tables["monthly_regressions"].height} monthly market-adjusted return-regression fits', flush=True)
    for name, tables in combined.items():
        pl.concat(tables, how='diagonal_relaxed').write_csv(out/f'{name}.csv')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--T', type=int, nargs='+', default=[12,24,60])
    parser.add_argument('--input', default=L.RESULTS_DIR)
    parser.add_argument('--out', default=None)
    args = parser.parse_args()
    source = Path(args.input)
    out = Path(args.out) if args.out else source/'return_prediction_market_adjusted'
    run(args.T, source, out)


if __name__ == '__main__':
    main()
