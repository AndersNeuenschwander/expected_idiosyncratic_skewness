"""Native sf-quant active optimization and explicit close-to-close execution timing."""
import datetime as dt
import numpy as np
import polars as pl
import sf_quant.optimizer as sfo

TARGET_TE = .05
FREQUENCIES = ('daily','weekly','monthly')
BOOKS = ('active','long_only')


class ZeroIneligibleTotal:
    """Native Constraint protocol: excluded names must have h_i + b_i = 0."""
    def __init__(self, eligible):
        self.indices=np.flatnonzero(~np.asarray(eligible,dtype=bool))

    def __call__(self,weights,**kwargs):
        benchmark=kwargs['benchmark_weights']
        return weights[self.indices]+benchmark[self.indices]==0


def constraints_for(book):
    if book not in BOOKS:
        raise ValueError(f'Unknown book: {book}')
    result=[sfo.ZeroInvestment(),sfo.ZeroBeta()]
    if book=='long_only':
        result.append(sfo.LongOnly())
    return result


def rebalance_schedule(calendar,frequency,execution_lag=1):
    """Signal at close d, execute at close d+lag, first return on d+lag+1.

    Weekly/monthly signals use the last actual trading day in the period.
    A full trading-session execution lag is the default, avoiding same-close fills.
    """
    if frequency not in FREQUENCIES or execution_lag<1:
        raise ValueError('Choose daily/weekly/monthly and execution lag >= 1 trading session')
    days=sorted(set(calendar))
    groups={}
    for i,date in enumerate(days):
        key=date if frequency=='daily' else (date.isocalendar()[:2] if frequency=='weekly' else (date.year,date.month))
        groups[key]=i
    return pl.DataFrame([{'signal_date':days[i],'execution_date':days[i+execution_lag],
                          'first_return_date':days[i+execution_lag+1]}
                         for i in sorted(groups.values()) if i+execution_lag+1<len(days)],
                        schema={'signal_date':pl.Date,'execution_date':pl.Date,'first_return_date':pl.Date})


def optimizer_input(date,assets,benchmark,signals,min_scored=200,alpha_mode='ic_idio'):
    if alpha_mode not in ('ic_idio','ic_only','ic_is'):
        raise ValueError("alpha_mode must be 'ic_idio', 'ic_only' or 'ic_is'")
    if any(not frame.is_empty() and frame['date'].unique().to_list()!=[date]
           for frame in (assets,benchmark,signals)):
        raise ValueError('Snapshot dates must equal signal date')
    b=benchmark.select('date','barrid',pl.col('weight').alias('benchmark_weight'))
    required_eligibility=['price','russell_1000','russell_2000']
    if any(c not in assets.columns for c in required_eligibility):
        raise ValueError('Native contemporaneous price and Russell membership fields are required')
    data=b.join(assets.select('date','barrid','predicted_beta','specific_risk',
                             *required_eligibility),
                on=['date','barrid'],how='left',validate='1:1')
    required=['predicted_beta','specific_risk','benchmark_weight']
    if not data.select(pl.all_horizontal([pl.col(c).is_finite() for c in required]).fill_null(False).all()).item():
        raise ValueError('Missing benchmark/risk inputs; do not silently drop or renormalize benchmark names')
    if data.filter((pl.col('specific_risk')<=0)|(pl.col('benchmark_weight')<0)).height:
        raise ValueError('Nonpositive specific risk or negative benchmark weights')
    if not np.isclose(data['benchmark_weight'].sum(),1.,atol=1e-7):
        raise ValueError('Native benchmark weights do not sum to one')
    forecast_col='E_skew' if 'E_skew' in signals.columns else 'E_window_max'
    signal_columns=['date','barrid',forecast_col,'score']+(['is'] if alpha_mode=='ic_is' else [])+(['forecast_asof'] if 'forecast_asof' in signals.columns else [])
    if 'forecast_asof' in signals.columns and (signals['forecast_asof']>=date).any():
        raise ValueError('Executed orders require a forecast from an earlier close')
    data=data.join(signals.select(signal_columns),on=['date','barrid'],how='left',validate='1:1')
    if data.filter(pl.col('score').is_finite()).height<min_scored:
        raise ValueError('Insufficient daily-refitted T60 signal coverage')
    data=data.with_columns((pl.col('specific_risk')/100).alias('idio_vol_annual'),pl.lit(.05).alias('skill_ic'),
        ((pl.col('price').is_finite() & (pl.col('price')>5.)).fill_null(False)
         & (pl.col('russell_1000').fill_null(False)|pl.col('russell_2000').fill_null(False))).alias('eligible'))
    alpha=(.05*pl.when(pl.col('score').is_finite()).then(pl.col('score')).otherwise(0.))
    if alpha_mode=='ic_idio': alpha=alpha*pl.col('specific_risk')/100
    elif alpha_mode=='ic_is': alpha=alpha*pl.col('is')
    return data.with_columns(alpha.fill_nan(None).fill_null(0.).alias('alpha')).sort('barrid')


def optimize_snapshot(data,components,book,target_te=TARGET_TE):
    """Risk components are native annual decimal F and specific VARIANCE D."""
    x,f,d=(np.asarray(a,dtype=float) for a in components)
    n=data.height
    if x.ndim!=2 or x.shape[0]!=n or f.shape!=(x.shape[1],x.shape[1]) or d.shape!=(n,):
        raise ValueError('Risk matrices do not align with sorted optimizer ids')
    if not all(np.isfinite(a).all() for a in (x,f,d)) or (d<=0).any() or (np.abs(x).sum(axis=1)==0).any():
        raise ValueError('Incomplete/invalid native factor model')
    f=(f+f.T)/2
    eigenvalues,eigenvectors=np.linalg.eigh(f)
    if eigenvalues.min() < -1e-8:
        raise ValueError('Native factor covariance is materially non-PSD')
    if eigenvalues.min()<0:
        f=(eigenvectors*np.maximum(eigenvalues,0))@eigenvectors.T
    ids=data['barrid'].to_list()
    eligible=data['eligible'].to_numpy() if 'eligible' in data.columns else np.ones(n,dtype=bool)
    constraints=constraints_for(book)
    if (~eligible).any():
        constraints.append(ZeroIneligibleTotal(eligible))
    weights=sfo.dynamic_mve_optimizer(
        ids=ids,alphas=data['alpha'].to_numpy(),factor_exposures=x,factor_covariance=f,
        specific_risk=d,constraints=constraints,target_active_risk=target_te,
        betas=data['predicted_beta'].to_numpy(),benchmark_weights=data['benchmark_weight'].to_numpy(),
        active_weights=True)
    if weights['barrid'].to_list()!=ids:
        raise ValueError('Native optimizer changed identifier order')
    h=weights['weight'].to_numpy().copy();b=data['benchmark_weight'].to_numpy()
    h[~eligible]=-b[~eligible]  # Remove solver round-off: exact zero TOTAL exposure.
    weights=weights.with_columns(pl.Series('weight',h))
    te=float(np.sqrt((x.T@h)@f@(x.T@h)+np.sum(d*h*h)))
    audit={'date':data['date'][0], 'sum_active_weight':float(h.sum()),
        'active_beta':float(h@data['predicted_beta'].to_numpy()), 'annualized_ex_ante_te':te,
        'min_total_weight':float((h+b).min()), 'gross_active_weight':float(np.abs(h).sum()),
        'gross_total_weight':float(np.abs(h+b).sum()), 'scored_names':data['score'].is_finite().sum(),
        'benchmark_names':n,'eligible_names':int(eligible.sum()),
        'excluded_benchmark_weight':float(b[~eligible].sum()),
        'max_excluded_total_weight':float(np.abs(h[~eligible]+b[~eligible]).max(initial=0.)),
        'factor_covariance_min_eigenvalue':float(eigenvalues.min())}
    if (not np.isfinite(h).all() or abs(audit['sum_active_weight'])>1e-6
        or abs(audit['active_beta'])>1e-6 or te>target_te+.01
        or (book=='long_only' and audit['min_total_weight'] < -1e-7)):
        raise ValueError(f'Native optimization failed post-solve constraint checks: {audit}')
    weights=weights.with_columns(pl.lit(te).alias('active_risk'),pl.lit(data['date'][0]).alias('date'),
        pl.Series('benchmark_weight',b),pl.Series('total_weight',b+h))
    return weights,audit


def simulate_daily(orders,schedule,asset_returns,benchmark,positions_dir=None):
    """Drift total holdings between executions; benchmark reconstitutes daily.

    Raw stock returns must be decimal. Missing held or benchmark returns are
    treated as zero, per the current backtest assumption.
    All returns are gross of trading costs and financing/borrow costs.
    """
    calendars=sorted(asset_returns['date'].unique().to_list())
    returns={date:dict(zip(g['barrid'].to_list(),g['return'].to_list()))
             for (date,),g in asset_returns.partition_by('date',as_dict=True).items()}
    benchmarks={date:dict(zip(g['barrid'].to_list(),g['weight'].to_list()))
                for (date,),g in benchmark.partition_by('date',as_dict=True).items()}
    targets={date:dict(zip(g['barrid'].to_list(),g['total_weight'].to_list()))
             for (date,),g in orders.partition_by('date',as_dict=True).items()}
    executions={row['execution_date']:row['signal_date'] for row in schedule.iter_rows(named=True)
                if row['signal_date'] in targets}
    held=None;previous_benchmark=None;rows=[];trades=[]
    position_frames=[];position_year=None;held_signal=None
    if positions_dir is not None:
        from pathlib import Path
        positions_dir=Path(positions_dir);positions_dir.mkdir(parents=True,exist_ok=True)

    def flush_positions(year):
        if position_frames:
            pl.concat(position_frames).write_parquet(positions_dir/f'daily_positions_{year}.parquet')
            position_frames.clear()

    def portfolio_return(weights,date):
        total=0.
        for barrid,weight in weights.items():
            if abs(weight)<1e-12:
                continue
            value=returns[date].get(barrid)
            if value is None or not np.isfinite(value):
                value=0.
            if value < -1:
                raise ValueError(f'Invalid return below -100% for held {barrid} on {date}')
            total+=weight*value
        return float(total)

    for date in calendars:
        if held is not None:
            if positions_dir is not None:
                if position_year is not None and date.year!=position_year:
                    flush_positions(position_year)
                position_year=date.year
                ids=sorted(set(held)|set(previous_benchmark))
                total_w=[held.get(b,0.) for b in ids]
                benchmark_w=[previous_benchmark.get(b,0.) for b in ids]
                position_frames.append(pl.DataFrame({'date':[date]*len(ids),'barrid':ids,
                    'last_signal_date':[held_signal]*len(ids),'total_weight':total_w,
                    'benchmark_weight':benchmark_w}).with_columns(
                    (pl.col('total_weight')-pl.col('benchmark_weight')).alias('active_weight')))
            total=portfolio_return(held,date)
            bret=portfolio_return(previous_benchmark,date)
            if total<=-1:
                raise ValueError('Nonpositive portfolio wealth')
            rows.extend({'date':date,'portfolio':name,'return':value}
                        for name,value in [('total',total),('benchmark',bret),('active',total-bret)])
            held={b:w*(1+(returns[date].get(b) if returns[date].get(b) is not None and np.isfinite(returns[date].get(b)) else 0.))/(1+total)
                  for b,w in held.items() if abs(w)>=1e-12}
        if date in executions:
            signal=executions[date]
            target=targets[signal]
            previous={} if held is None else held
            turnover=sum(abs(target.get(b,0.)-previous.get(b,0.)) for b in set(target)|set(previous))
            trades.append({'signal_date':signal,'execution_date':date,'turnover_total_l1':turnover})
            held=target.copy()
            held_signal=signal
        if held is not None:
            if date not in benchmarks or not np.isclose(sum(benchmarks[date].values()),1.,atol=1e-7):
                raise ValueError(f'Missing/incomplete benchmark at {date}')
            previous_benchmark=benchmarks[date]
    if positions_dir is not None:
        flush_positions(position_year)
    if not rows:
        raise ValueError('No realized daily returns after lagged execution')
    return pl.DataFrame(rows),pl.DataFrame(trades)


def simulate_interval_returns(orders,schedule,asset_returns,benchmark,positions_dir=None):
    """Apply start-of-interval holdings to compounded constituent returns.

    The portfolio is reset to the selected optimizer weights at each scheduled
    execution. Returns accrue from ``first_return_date`` through the next
    execution date (inclusive), since the old holdings earn the close-to-close
    return on the day a new portfolio is executed at the close. For each asset,
    daily gross returns are compounded first; those cumulative returns are then
    applied to the start weights. This is an interval buy-and-hold return, with
    no within-interval weight drift/rebalancing approximation.

    Benchmark returns are compounded from the native daily benchmark portfolio
    returns, using the prior close's benchmark weights each day. Missing held
    asset returns are treated as zero.
    """
    calendars=sorted(benchmark['date'].unique().to_list())
    returns={date:dict(zip(g['barrid'].to_list(),g['return'].to_list()))
             for (date,),g in asset_returns.partition_by('date',as_dict=True).items()}
    benchmarks={date:dict(zip(g['barrid'].to_list(),g['weight'].to_list()))
                for (date,),g in benchmark.partition_by('date',as_dict=True).items()}
    targets={date:dict(zip(g['barrid'].to_list(),g['total_weight'].to_list()))
             for (date,),g in orders.partition_by('date',as_dict=True).items()}
    rows=[];trades=[];position_frames=[]
    scheduled=list(schedule.sort('execution_date').iter_rows(named=True))
    scheduled=[row for row in scheduled if row['signal_date'] in targets]
    if not scheduled:
        raise ValueError('No scheduled orders for interval return calculation')

    def compound_asset(weights,interval_dates):
        gross={b:1. for b,w in weights.items() if abs(w)>=1e-12}
        for date in interval_dates:
            day=returns.get(date,{})
            for barrid in gross:
                value=day.get(barrid)
                if value is None or not np.isfinite(value):
                    value=0.
                if value < -1:
                    raise ValueError(f'Invalid return below -100% for held {barrid} on {date}')
                gross[barrid]*=1+value
        return sum(weights[b]*(gross[b]-1) for b in gross)

    for i,row in enumerate(scheduled):
        signal=row['signal_date'];first=row['first_return_date']
        execution=row['execution_date']
        next_execution=scheduled[i+1]['execution_date'] if i+1<len(scheduled) else None
        interval_dates=[d for d in calendars if d>=first and (next_execution is None or d<=next_execution)]
        if not interval_dates:
            continue
        total_weights=targets[signal]
        total_return=compound_asset(total_weights,interval_dates)
        benchmark_return=1.
        previous_benchmark=None
        for date in interval_dates:
            # The daily benchmark return is earned by yesterday's close weights.
            if previous_benchmark is None:
                previous_benchmark=benchmarks.get(first-dt.timedelta(days=1))
                if previous_benchmark is None:
                    # Find the immediately preceding available benchmark session.
                    prior=[d for d in benchmarks if d<date]
                    previous_benchmark=benchmarks[max(prior)] if prior else None
            if previous_benchmark is None:
                raise ValueError(f'Missing prior benchmark snapshot before {date}')
            day_return=compound_asset(previous_benchmark,[date])
            benchmark_return*=1+day_return
            previous_benchmark=benchmarks.get(date)
            if previous_benchmark is None:
                raise ValueError(f'Missing benchmark snapshot at {date}')
        benchmark_return-=1
        if total_return<=-1:
            raise ValueError('Nonpositive interval portfolio wealth')
        end=interval_dates[-1]
        rows.extend({'date':end,'interval_start':first,'interval_end':end,'portfolio':name,'return':value}
                    for name,value in [('total',total_return),('benchmark',benchmark_return),
                                       ('active',total_return-benchmark_return)])
        previous=targets[scheduled[i-1]['signal_date']] if i else {}
        trades.append({'signal_date':signal,'execution_date':execution,
                       'turnover_total_l1':sum(abs(total_weights.get(b,0.)-previous.get(b,0.))
                                               for b in set(total_weights)|set(previous))})
        if positions_dir is not None:
            ids=sorted(set(total_weights)|set(benchmarks.get(execution,{})))
            b=benchmarks.get(execution,{})
            position_frames.append(pl.DataFrame({'date':[execution]*len(ids),'barrid':ids,
                'last_signal_date':[signal]*len(ids),'total_weight':[total_weights.get(x,0.) for x in ids],
                'benchmark_weight':[b.get(x,0.) for x in ids]}).with_columns(
                    (pl.col('total_weight')-pl.col('benchmark_weight')).alias('active_weight')))
    if positions_dir is not None and position_frames:
        from pathlib import Path
        folder=Path(positions_dir);folder.mkdir(parents=True,exist_ok=True)
        pl.concat(position_frames).write_parquet(folder/'interval_positions.parquet')
    if not rows:
        raise ValueError('No realized interval returns after lagged execution')
    return pl.DataFrame(rows),pl.DataFrame(trades)
