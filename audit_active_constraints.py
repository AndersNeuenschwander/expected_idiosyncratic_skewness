"""Audit saved active-portfolio weights against optimizer constraints.

Reads each frequency/book's optimizer_weights.parquet, optimizer_inputs.parquet,
optimizer_checks.csv and daily_returns.parquet. Writes snapshot-level and
summary CSVs under the backtest results root.
"""
from pathlib import Path
import numpy as np
import polars as pl

ROOT=Path('results/train_2000_2019/active_backtest_results_T60_price5_russell')
TOL=1e-6


def audit_variant(frequency,book):
    folder=ROOT/f'{frequency}_{book}'
    weights=pl.read_parquet(folder/'optimizer_weights.parquet')
    inputs=pl.read_parquet(folder/'optimizer_inputs.parquet')
    if 'eligible' not in inputs.columns:
        inputs=inputs.with_columns(((pl.col('price').is_finite()&(pl.col('price')>5.)) &
            (pl.col('russell_1000').fill_null(False)|pl.col('russell_2000').fill_null(False))).alias('eligible'))
    grouped=[]
    for date,w in weights.partition_by('date',as_dict=True).items():
        date=date[0] if isinstance(date,tuple) else date
        x=inputs.filter(pl.col('date')==w['model_date'][0] if 'model_date' in w.columns else pl.col('date')==date)
        if x.is_empty():
            # Inputs are indexed by execution date; use explicit order metadata.
            exec_date=w['execution_date'][0] if 'execution_date' in w.columns else date
            x=inputs.filter(pl.col('date')==exec_date)
        joined=w.select('barrid','weight','total_weight').join(
            x.select('barrid','benchmark_weight','predicted_beta','eligible'),on='barrid',how='left',validate='1:1')
        if joined['eligible'].null_count():
            raise ValueError(f'Inputs missing for {frequency}/{book} {date}')
        active_sum=float(joined['weight'].sum())
        beta=float((joined['weight']*joined['predicted_beta']).sum())
        te=float(w['active_risk'][0]) if 'active_risk' in w.columns else float('nan')
        excluded=~joined['eligible']
        excluded_total=float(joined.filter(excluded)['total_weight'].abs().max() or 0.)
        min_total=float(joined['total_weight'].min())
        total_sum=float(joined['total_weight'].sum())
        grouped.append({'date':date,'signal_date':w['date'][0], 'execution_date':w['execution_date'][0] if 'execution_date' in w.columns else date,
            'net_active_weight':active_sum,'active_beta':beta,'ex_ante_te':te,'total_weight_sum':total_sum,
            'minimum_total_weight':min_total,'excluded_max_abs_total_weight':excluded_total,
            'excluded_names':int(excluded.sum()),'long_only_violation':max(0.,-min_total),
            'net_weight_violation':abs(active_sum),'beta_violation':abs(beta),'te_violation':max(0.,te-.05)})
    detail=pl.DataFrame(grouped).sort('date')
    detail.write_csv(folder/'constraint_adherence_by_snapshot.csv')
    summary={'frequency':frequency,'book':book,'snapshots':detail.height,
        'max_abs_net_active_weight':detail['net_active_weight'].abs().max(),
        'max_abs_active_beta':detail['active_beta'].abs().max(),
        'max_ex_ante_te':detail['ex_ante_te'].max(),
        'max_long_only_violation':detail['long_only_violation'].max(),
        'max_excluded_total_weight':detail['excluded_max_abs_total_weight'].max(),
        'snapshots_net_weight_over_tol':detail.filter(pl.col('net_weight_violation')>TOL).height,
        'snapshots_beta_over_tol':detail.filter(pl.col('beta_violation')>TOL).height,
        'snapshots_te_over_target':detail.filter(pl.col('te_violation')>TOL).height,
        'snapshots_long_only_violation':detail.filter(pl.col('long_only_violation')>TOL).height,
        'snapshots_excluded_weight_nonzero':detail.filter(pl.col('excluded_max_abs_total_weight')>TOL).height}
    returns=pl.read_parquet(folder/'daily_returns.parquet')
    active=returns.filter(pl.col('portfolio')=='active')['return']
    scale=252 if frequency=='daily' else (52 if frequency=='weekly' else 12)
    summary['realized_annualized_active_te']=float(active.std()*scale**.5)
    summary['realized_observations']=active.len()
    return detail,summary


def main():
    summaries=[]
    for frequency in ('daily','weekly','monthly'):
        for book in ('active','long_only'):
            _,summary=audit_variant(frequency,book)
            summaries.append(summary)
    pl.DataFrame(summaries).write_csv(ROOT/'constraint_adherence_summary.csv')
    print(pl.DataFrame(summaries))

if __name__=='__main__':
    main()
