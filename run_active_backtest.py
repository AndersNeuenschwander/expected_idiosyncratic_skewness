"""Prepare or execute six native sf-quant active backtests of negative daily T60 EIS."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path

import polars as pl

import skew_lib as L
from active_backtest import (FREQUENCIES,BOOKS,TARGET_TE,optimizer_input,optimize_snapshot,
                              rebalance_schedule,simulate_daily,simulate_interval_returns)
from build_daily_skew import DEFAULT_CACHE,VERSION

DEFAULT_OUT=Path(L.RESULTS_DIR)/'active_backtest_results_T60_price5_russell'


def prepare_plan(out,cache,start,end,frequencies,books,execution_lag=1,update_run_plan=True,alpha_mode='ic_idio',signal_version=VERSION):
    if start<L.TRAIN_START or end>L.TRAIN_END or start>end or execution_lag<1:
        raise ValueError('Use training dates and at least one full session of execution delay')
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for frequency in frequencies:
        for book in books:
            folder=out/f'{frequency}_{book}';folder.mkdir(exist_ok=True)
            spec={'horizon_months':60,'signal':'negative z-score of daily-refitted expected Barra skewness, no additional clipping',
                'signal_version':signal_version,'frequency':frequency,'book':book,
                'target_annualized_tracking_error':TARGET_TE,
                'eligibility':'optimization-day price > 5 AND (russell_1000 OR russell_2000)',
                'exclusion_constraint':'h_i + b_i = 0 for every ineligible asset; benchmark unchanged',
                'exit_timing':'assets failing the optimization-day price/index screen receive zero total weight at that optimization',
                'eligibility_observation':'scheduled execution-date price/index fields and risk model; prior-close forecast',
                'constraints':['ZeroInvestment','ZeroBeta']+(['LongOnly(total=h+b)'] if book=='long_only' else []),
                'native_optimizer':'sf_quant.optimizer.dynamic_mve_optimizer',
                'active_weights':True,'alpha':({'ic_idio':'skill_ic * negative_z_score * idio_vol_annual','ic_only':'skill_ic * negative_z_score','ic_is':'skill_ic * negative_z_score * idiosyncratic_skewness'}[alpha_mode]),
                'alpha_mode':alpha_mode,
                'skill_ic':0.05,'idiosyncratic_volatility':'native annual specific_risk / 100',
                'benchmark':'sf_quant.data.load_benchmark: native daily in-universe cap weights',
                'execution_lag_trading_sessions':execution_lag,
                'execution':'forecast at d close; optimize and execute at d+lag close with current price/index/risk; first return d+lag+1',
                'constraint_measurement':'execution-date native model/benchmark; drift changes exposures between rebalances',
                'holding_rule':'total holdings drift between executions; actual benchmark reconstitutes daily',
                'unscored_names':'retain full benchmark; alpha zero for names without signal',
                'missing_risk_policy':'fail; never silently drop/reweight benchmark constituents',
                'missing_held_return_policy':'assume zero return for missing or nonfinite held-asset return',
                'costs':'gross; no transaction, borrow or financing costs',
                'start':str(start),'end':str(end),'signal_cache':str(Path(cache).resolve())}
            (folder/'configuration.json').write_text(json.dumps(spec,indent=2)+'\n')
            rows.append({'frequency':frequency,'book':book,'start':start,'end':end,
                         'target_te':TARGET_TE,'execution_lag':execution_lag,'results':str(folder)})
    # Array workers update distinct variants without truncating the six-run plan.
    if update_run_plan:
        plan_path=out/'run_plan.csv'
        existing=pl.read_csv(plan_path,try_parse_dates=True).to_dicts() if plan_path.exists() else []
        merged={(r['frequency'],r['book']):r for r in existing}
        merged.update({(r['frequency'],r['book']):r for r in rows})
        temporary=out/f'.run_plan_{os.getpid()}.csv'
        pl.DataFrame(list(merged.values())).sort('frequency','book').write_csv(temporary)
        temporary.replace(plan_path)
    return rows


def execute_daily_optimization_chunk(plan,cache,start,end,chunk_index,chunk_size=180,alpha_mode='ic_idio',signal_version=VERSION,start_index=None):
    """Optimize a disjoint chunk of daily snapshots for one book.

    Weekly/monthly runs should reuse these dated snapshots at their respective
    signal dates instead of invoking the optimizer again.
    """
    import sf_quant.data as sfd
    cache=Path(cache);folder=Path(plan['results'])
    manifest=cache/'signal_specification.json'
    if not manifest.exists() or json.loads(manifest.read_text()).get('version')!=signal_version:
        raise ValueError('Build the current daily signal cache first')
    coverage_path=cache/'forecast_coverage.json'
    if not coverage_path.exists(): raise ValueError('No daily forecast coverage manifest')
    coverage=json.loads(coverage_path.read_text())
    mature=L.TRAIN_START.replace(year=L.TRAIN_START.year+10)
    if (coverage['signal_specification']!=json.loads(manifest.read_text())
        or dt.date.fromisoformat(coverage['built_start'])>max(start,mature)
        or dt.date.fromisoformat(coverage['built_end'])<end):
        raise ValueError('Daily forecast cache does not cover requested training dates')
    signal_dir=cache/'signals' if (cache/'signals').is_dir() else cache
    paths=sorted(signal_dir.glob('signals_*.parquet'))
    signals=pl.scan_parquet(paths).filter(pl.col('date').is_between(start,end)).collect()
    if signals.is_empty(): raise ValueError('No daily signal rows available')
    dates=sfd.load_assets(start,end,columns=['date'],in_universe=True)['date'].unique().sort().to_list()
    schedule=rebalance_schedule(dates,'daily',int(plan['execution_lag']))
    schedule=schedule.filter(pl.col('signal_date')>=signals['date'].min())
    lo=chunk_index*chunk_size if start_index is None else start_index
    hi=min(lo+chunk_size,schedule.height)
    if lo>=schedule.height: raise ValueError(f'Chunk {chunk_index} starts beyond {schedule.height} daily snapshots')
    schedule=schedule.slice(lo,hi-lo)
    groups={d:g for (d,),g in signals.partition_by('date',as_dict=True).items()}
    weights=[];audits=[];inputs=[]
    for i,row in enumerate(schedule.iter_rows(named=True),1):
        signal_date=row['signal_date'];execution=row['execution_date']
        if signal_date not in groups: raise ValueError(f'Missing daily refit at {signal_date}')
        assets=sfd.load_assets_by_date(execution,in_universe=False,columns=[
            'date','barrid','predicted_beta','specific_risk','price','russell_1000','russell_2000'])
        benchmark=sfd.load_benchmark(execution,execution)
        forecast=groups[signal_date].with_columns(pl.col('date').alias('forecast_asof'),pl.lit(execution).alias('date'))
        data=optimizer_input(execution,assets,benchmark,forecast,alpha_mode=alpha_mode)
        components=sfd.construct_factor_model_components(execution,data['barrid'].to_list())
        # Retry numerical solver failures with a higher iteration budget, then SCS.
        import cvxpy as cp
        original_solve=cp.Problem.solve
        def resilient_solve(problem,*solve_args,**solve_kwargs):
            try:
                return original_solve(problem,*solve_args,**solve_kwargs)
            except cp.error.SolverError:
                try:
                    return original_solve(problem,solver='CLARABEL',max_iter=1000,
                        tol_gap_abs=1e-8,tol_gap_rel=1e-8,tol_feas=1e-8)
                except cp.error.SolverError:
                    return original_solve(problem,solver='SCS',eps=1e-6,max_iters=100000)
        with __import__('unittest.mock',fromlist=['patch']).patch.object(cp.Problem,'solve',resilient_solve):
            w,audit=optimize_snapshot(data,components,plan['book'])
        audit['signal_date']=signal_date
        w=w.with_columns(pl.col('date').alias('model_date'),pl.lit(signal_date).alias('date'),pl.lit(execution).alias('execution_date'))
        weights.append(w);audits.append(audit);inputs.append(data)
        if i%30==0: print(f"{plan['book']} chunk {chunk_index}: {i}/{schedule.height} daily optimizations",flush=True)
    shard=folder/'optimization_shards';shard.mkdir(parents=True,exist_ok=True)
    weights_df=pl.concat(weights)
    suffix=f'{lo:05d}_{hi-1:05d}' if start_index is not None else f'{chunk_index:03d}'
    weights_df.write_parquet(shard/f'weights_{suffix}.parquet')
    pl.concat(inputs).write_parquet(shard/f'inputs_{suffix}.parquet')
    pl.DataFrame(audits).write_csv(shard/f'checks_{suffix}.csv')
    schedule.write_csv(shard/f'schedule_{suffix}.csv')
    print(f"Saved {weights_df['date'].n_unique()} snapshots to {shard}",flush=True)


def finalize_from_daily_shards(plans,cache,start,end):
    """Reuse completed daily solves for daily, weekly, and monthly schedules."""
    import sf_quant.data as sfd
    import sf_quant.performance as sfp
    from sf_quant.schema.returns_schema import MultiPortfolioRetSchema
    from backtest_reporting import save_reports

    dates=sfd.load_assets(start,end,columns=['date'],in_universe=True)['date'].unique().sort().to_list()
    signals_min=None
    for book in BOOKS:
        daily_folder=Path(plans[0]['results']).parent/f'daily_{book}'
        shard_dir=daily_folder/'optimization_shards'
        paths=sorted(shard_dir.glob('weights_*.parquet'))
        if not paths: raise ValueError(f'No optimization shards found in {shard_dir}')
        all_orders=pl.concat([pl.read_parquet(p) for p in paths]).sort('date')
        checks_paths=sorted(shard_dir.glob('checks_*.csv'))
        all_checks=pl.concat([pl.read_csv(p,try_parse_dates=True) for p in checks_paths]).sort('signal_date')
        inputs_paths=sorted(shard_dir.glob('inputs_*.parquet'))
        all_inputs=pl.concat([pl.read_parquet(p) for p in inputs_paths]).sort('date')
        for plan in [p for p in plans if p['book']==book]:
            frequency=plan['frequency']; folder=Path(plan['results']); folder.mkdir(parents=True,exist_ok=True)
            schedule=rebalance_schedule(dates,frequency,plan['execution_lag'])
            schedule=schedule.filter(pl.col('signal_date').is_in(all_orders['date'].to_list()))
            if schedule.is_empty(): raise ValueError(f'No matching {frequency} signal dates in daily shards')
            chosen=schedule['signal_date'].to_list()
            orders=all_orders.filter(pl.col('date').is_in(chosen))
            checks=all_checks.filter(pl.col('signal_date').is_in(chosen))
            inputs=all_inputs.filter(pl.col('date').is_in(schedule['execution_date'].to_list()))
            orders.write_parquet(folder/'optimizer_weights.parquet')
            inputs.write_parquet(folder/'optimizer_inputs.parquet')
            checks.write_csv(folder/'optimizer_checks.csv'); schedule.write_csv(folder/'execution_schedule.csv')
            realized=sfd.load_assets(orders['execution_date'].min(),end,columns=['date','barrid','return'],in_universe=False).with_columns(pl.col('return')/100)
            benchmark=sfd.load_benchmark(orders['execution_date'].min(),end)
            if frequency=='daily':
                returns,trades=simulate_daily(orders,schedule,realized,benchmark,positions_dir=folder/'positions')
            else:
                returns,trades=simulate_interval_returns(orders,schedule,realized,benchmark,positions_dir=folder/'positions')
            returns=MultiPortfolioRetSchema.validate(returns)
            returns.write_csv(folder/'daily_returns.csv'); returns.write_parquet(folder/'daily_returns.parquet')
            trades.write_csv(folder/'turnover.csv')
            save_reports(folder,returns,checks,trades,f'T60 {frequency} / {book}')
            sfp.generate_multi_returns_summary_table(returns).write_csv(folder/'performance_summary.csv')
            active=returns.filter(pl.col('portfolio')=='active')['return']
            scale=252 if frequency=='daily' else (52 if frequency=='weekly' else 12)
            pl.DataFrame([{'target_annualized_te':TARGET_TE,'realized_annualized_te':float(active.std()*scale**.5),
                'max_signal_date_ex_ante_te':checks['annualized_ex_ante_te'].max(),
                'rebalance_count':len(chosen),'return_intervals':active.len()}]).write_csv(folder/'tracking_error_summary.csv')
            print(f'Finalized {frequency}/{book}: {folder}',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frequency',choices=[*FREQUENCIES,'all'],default='all')
    parser.add_argument('--book',choices=[*BOOKS,'all'],default='all')
    parser.add_argument('--start',type=dt.date.fromisoformat,default=L.TRAIN_START)
    parser.add_argument('--end',type=dt.date.fromisoformat,default=L.TRAIN_END)
    parser.add_argument('--signals',default=str(DEFAULT_CACHE))
    parser.add_argument('--out',default=str(DEFAULT_OUT))
    parser.add_argument('--alpha-mode',choices=['ic_idio','ic_only','ic_is'],default='ic_idio')
    parser.add_argument('--signal-version',default=VERSION)
    parser.add_argument('--execution-lag',type=int,default=1)
    parser.add_argument('--optimization-chunk',type=int,help='Optimize one zero-based chunk of daily snapshots')
    parser.add_argument('--optimization-start-index',type=int,help='Explicit zero-based first daily optimization index')
    parser.add_argument('--chunk-size',type=int,default=180)
    parser.add_argument('--finalize-shards',action='store_true',help='Build all frequency results from completed daily optimization shards')
    parser.add_argument('--execute',action='store_true',help='Run optimizations and performance; default writes configurations only')
    args=parser.parse_args()
    frequencies=FREQUENCIES if args.frequency=='all' else [args.frequency]
    books=BOOKS if args.book=='all' else [args.book]
    plans=prepare_plan(args.out,args.signals,args.start,args.end,frequencies,books,args.execution_lag,
                       update_run_plan=args.optimization_chunk is None and args.optimization_start_index is None,alpha_mode=args.alpha_mode,signal_version=args.signal_version)
    print(f'Prepared {len(plans)} variants under {args.out}',flush=True)
    if args.finalize_shards:
        finalize_from_daily_shards(plans,args.signals,args.start,args.end)
    if args.execute:
        if args.optimization_chunk is not None or args.optimization_start_index is not None:
            if args.chunk_size<1 or len(plans)!=1:
                raise ValueError('Chunk optimization requires one selected book and a positive chunk size')
            execute_daily_optimization_chunk(plans[0],args.signals,args.start,args.end,
                                             args.optimization_chunk or 0,args.chunk_size,args.alpha_mode,args.signal_version,args.optimization_start_index)
        else:
            raise ValueError('Use --optimization-chunk for optimization or --finalize-shards after all chunks finish')


if __name__=='__main__':
    main()
