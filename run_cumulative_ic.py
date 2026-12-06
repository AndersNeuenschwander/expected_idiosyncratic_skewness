"""Save native sf-quant monthly cumulative rank ICs for beta-adjusted returns."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import polars as pl
import sf_quant.performance as sfp
from sf_quant.schema.alpha_schema import AlphaSchema
from sf_quant.schema.returns_schema import SecurityRetSchema
from sf_quant.schema.ic_schema import ICSchema

import skew_lib as L
from return_factors import LOADING_NAMES, attach_market_target
from run_return_prediction import mean_test

TARGET = 'market_adjusted_return_next'
SIGNALS = {'expected_skew': 'E_skew', 'anti_lottery_score': 'score'}


def calculate_ics(sample, column):
    """Align t signal with t+1 outcome; native function receives one monthly row.

    Native generate_alpha_ics log-compounds its return input even for window=1.
    Encode the realized return's ranks into (0,1], preserving exact Spearman IC
    while allowing market-adjusted returns below -100%. This is never a predictor.
    """
    data = sample.filter(
        (pl.col('month') >= L.TRAIN_START)
        & (pl.col('month').dt.offset_by('1mo') <= L.TRAIN_END)
        & pl.col(column).is_finite() & pl.col(TARGET).is_finite())
    data = data.with_columns(pl.col('month').dt.offset_by('1mo').alias('date'))
    alphas = AlphaSchema.validate(data.select('date', 'barrid', pl.col(column).cast(pl.Float64).alias('alpha')))
    returns = SecurityRetSchema.validate(data.select('date', 'barrid',
        (pl.col(TARGET).rank(method='average').over('date')/pl.len().over('date')).cast(pl.Float64).alias('return')))
    ics = sfp.generate_alpha_ics(alphas, returns, method='rank', window=1).sort('date')
    ics = ICSchema.validate(ics.filter(pl.col('ic').is_finite() & (pl.col('n') >= 3))
                               .with_columns(pl.col('n').cast(pl.Int64)))
    if ics.is_empty():
        raise ValueError(f'No finite ICs for {column}')
    # Guard the adapter against future changes in the installed package's timing.
    direct = data.group_by('date').agg(pl.corr(column, TARGET, method='spearman').alias('direct_ic'))
    checked = ics.join(direct, on='date', how='left')
    if checked['direct_ic'].null_count() or checked.select(
            (pl.col('ic')-pl.col('direct_ic')).abs().max()).item() > 1e-10:
        raise ValueError('Native sf-quant IC differs from explicitly aligned monthly rank correlation')
    return ics.with_columns(pl.col('ic').cum_sum().alias('cumulative_ic'),
                           pl.col('date').dt.offset_by('-1mo').alias('formation_month'))


def save_native_chart(ics, title, path):
    """Bridge native chart's Polars input to this Seaborn's Mapping interface."""
    import sf_quant.performance.charts as native_charts

    lineplot = native_charts.sns.lineplot

    def compatible_lineplot(*args, data=None, **kwargs):
        if isinstance(data, pl.DataFrame):
            data = data.to_dict(as_series=False)
        return lineplot(*args, data=data, **kwargs)

    try:
        with patch.object(native_charts.sns, 'lineplot', compatible_lineplot):
            sfp.generate_ic_chart(ICSchema.validate(ics.select('date','ic','n')),
                title=title, ic_type='Rank', file_name=str(path))
    finally:
        plt.close('all')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--T', nargs='+', type=int, default=[12,24,60])
    parser.add_argument('--input', default=L.RESULTS_DIR)
    parser.add_argument('--stage', default=None)
    parser.add_argument('--out', default=None)
    args = parser.parse_args()
    source = Path(args.input)
    stage = Path(args.stage) if args.stage else source/'return_prediction_market_adjusted'
    out = Path(args.out) if args.out else source/'cumulative_ic_market_adjusted'
    if out.resolve() in (source.resolve(), stage.resolve()):
        parser.error('--out must be a separate IC results directory')
    out.mkdir(parents=True, exist_ok=True)
    factors = pl.read_csv(
        stage/'factors_monthly.csv', try_parse_dates=True)
    factors = factors.filter(pl.col('month').is_between(L.TRAIN_START,L.TRAIN_END))
    loadings = L.read_training_parquet(stage/'factor_loadings.parquet')
    summaries, all_ics = [], []
    for horizon in args.T:
        sig = L.read_training_parquet(source/f'signal_T{horizon}.parquet')
        sample = attach_market_target(sig,factors).join(loadings, on=['month','barrid'], how='left')
        required = ['E_skew', 'predicted_beta', *LOADING_NAMES]
        sample = sample.filter(pl.all_horizontal([pl.col(c).is_finite() for c in required]))
        # Match eligible regression dates as well as stock-level formation filters.
        dates = pl.read_csv(stage/f'monthly_regressions_T{horizon}.csv', try_parse_dates=True)
        sample = sample.filter(pl.col('month').is_in(dates['formation_month'].unique().implode()))
        for label, column in SIGNALS.items():
            ic = calculate_ics(sample,column)
            path = out/f'cumulative_rank_ic_T{horizon}_{label}'
            ic.write_csv(path.with_suffix('.csv'))
            save_native_chart(ic, f'T={horizon}: {label}, beta-adjusted next-month returns',
                              path.with_suffix('.png'))
            mean, ti, th = mean_test(ic['ic'],horizon-1)
            summaries.append({'horizon_months': horizon, 'signal': label, 'months': ic.height,
                'first_return_month': ic['date'].min(), 'last_return_month': ic['date'].max(),
                'mean_rank_ic': mean, 't_mean_iid': ti, 't_mean_hac': th,
                'hac_lags': min(horizon-1,ic.height-1), 'final_cumulative_ic': ic['cumulative_ic'][-1],
                'ic_std': ic['ic'].std(), 'positive_ic_share': (ic['ic']>0).mean(),
                'mean_stock_count': ic['n'].mean()})
            all_ics.append(ic.with_columns(pl.lit(horizon).alias('horizon_months'),pl.lit(label).alias('signal')))
            print(f'T{horizon} {label}: {ic.height} IC months; cumulative={ic["cumulative_ic"][-1]:.6f}',flush=True)
    pl.DataFrame(summaries).write_csv(out/'ic_summary.csv')
    pl.concat(all_ics).write_csv(out/'cumulative_rank_ic.csv')
    (out/'specification.json').write_text(json.dumps({
        'function': 'sf_quant.performance.generate_alpha_ics(method=rank, window=1)',
        'chart_function': 'sf_quant.performance.generate_ic_chart',
        'chart_adapter': 'convert Polars to Mapping only at the native Seaborn lineplot boundary',
        'alignment': 'signal from t is dated at the month t+1 return observation explicitly; no row shift',
        'return_target': 'ret_next - predicted_beta_t * market_return_next',
        'return_encoding': 'within-date ranks divided by stock count, preserving Spearman IC exactly',
        'reason_for_encoding': 'native log compounding cannot accept adjusted returns <= -1',
        'cumulative_statistic': 'arithmetic cumulative sum of monthly rank IC, not compounded returns',
        'sample': 'matched eligible stock-month sample from market-adjusted return regressions',
        'source_input': str(source.resolve()), 'return_stage': str(stage.resolve()),
        'horizons': args.T, 'training_end': str(L.TRAIN_END),
    },indent=2)+'\n')


if __name__=='__main__':
    main()
