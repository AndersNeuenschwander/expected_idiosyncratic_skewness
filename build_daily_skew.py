"""Build causal, daily-refitted 60-month Barra expected-skewness forecasts."""
import argparse
import calendar
import datetime as dt
import json
from pathlib import Path

import numpy as np
import polars as pl

import skew_lib as L

VERSION = 'barra_daily_60m_full_calendar_raw_z_v2'
DEFAULT_CACHE = Path(L.RESULTS_DIR)/'active_backtests_T60'/'daily_signal_cache'
# --refit monthly_pooled: one pooled regression per month (all of that month's stock-days), Fama-MacBeth inference.
POOLED_VERSION = VERSION+'_monthly_pooled_fm'
DEFAULT_POOLED_CACHE = Path(L.RESULTS_DIR)/'active_backtests_T60'/'monthly_pooled_signal_cache'


def lag_anchor(date):
    year = date.year-5
    return date.replace(year=year, day=min(date.day, calendar.monthrange(year,date.month)[1]))


def monthly_momentum(panel):
    # Preserve the first-stage characteristic: completed months t-12..t-2.
    p = panel.sort('barrid','month').with_columns((pl.col('n_ret')>0).cast(pl.Int32).alias('_valid'))
    return (p.with_columns(
        pl.col('log_ret').rolling_sum_by('month',window_size='11mo').over('barrid').alias('_log'),
        pl.col('_valid').rolling_sum_by('month',window_size='11mo').over('barrid').alias('_n'))
        .select('barrid',pl.col('month').dt.offset_by('2mo'),
                pl.when(pl.col('_n')>=8).then(pl.col('_log').exp()-1).alias('mom')))


def daily_features(assets, industries, momentum, year):
    """Use daily residuals over (d-60 calendar months,d], with paper footnote 4."""
    p = assets.sort('barrid','date').with_columns(
        (pl.col('specific_return')/100).alias('_epsilon'),
        (pl.col('specific_risk')/100).alias('specific_risk'))
    p = p.with_columns(pl.col('_epsilon').is_finite().fill_null(False).cast(pl.Int32).alias('_n'),
        pl.when(pl.col('_epsilon').is_finite()).then(pl.col('_epsilon')**2).otherwise(0.).alias('_s2'),
        pl.when(pl.col('_epsilon').is_finite()).then(pl.col('_epsilon')**3).otherwise(0.).alias('_s3'))
    p = p.with_columns(*[pl.col(c).rolling_sum_by('date',window_size='60mo').over('barrid').alias(o)
                         for c,o in [('_n','n_residuals'),('_s2','sum_e2'),('_s3','sum_e3')]])
    p = p.filter(pl.col('date').dt.year()==year)
    m2 = pl.col('sum_e2')/(pl.col('n_residuals')-1)
    m3 = pl.col('sum_e3')/(pl.col('n_residuals')-2)
    # Do not mistake the 80% missing-day allowance for a shorter initial horizon.
    mature = dt.date(L.TRAIN_START.year+5,L.TRAIN_START.month,L.TRAIN_START.day)
    valid = (pl.col('date')>=mature)&(pl.col('n_residuals')>=L.MIN_FRAC*21*60)&(pl.col('n_residuals')>2)&(m2>0)
    p = p.with_columns(pl.when(valid).then(m2.sqrt()).alias('iv'),
        pl.when(valid).then(m3/m2**1.5).alias('is'),pl.col('date').dt.truncate('1mo').alias('month'))
    p = p.join(momentum,on=['month','barrid'],how='left').join(industries,on=['date','barrid'],how='left')
    p = p.with_columns((pl.col('in_universe').fill_null(False)&pl.col('market_cap').is_finite()
                       &(pl.col('market_cap')>0)).alias('_eligible'))
    size = (pl.col('market_cap').rank('ordinal').over('date','_eligible')-1)*3//pl.len().over('date','_eligible')
    p = p.with_columns(pl.when(pl.col('_eligible')).then(size).alias('_size')).with_columns(
        (pl.col('_size')==0).cast(pl.Float64).alias('small'),
        (pl.col('_size')==1).cast(pl.Float64).alias('medium'))
    p = p.with_columns(*[pl.col(c).clip(pl.col(c).quantile(L.WINSOR).over('date'),
        pl.col(c).quantile(1-L.WINSOR).over('date')).alias(c) for c in ['is','iv','mom']])
    return p.select('date','barrid','is','iv','mom','small','medium','industry','in_universe',
                    'predicted_beta','specific_risk','market_cap','n_residuals')


def align_daily_targets(current,history):
    """Align all dates in a partition once; equivalent to daily as-of joins."""
    history=history.filter(pl.col('in_universe').fill_null(False)).drop_nulls([*L.REGRESSORS,'industry'])
    history=history.filter(pl.all_horizontal([pl.col(c).is_finite() for c in L.REGRESSORS]))
    lag=history.select('barrid',pl.col('date').alias('lag_feature_date'),
        *[pl.col(c).alias(f'{c}_lag') for c in [*L.REGRESSORS,'industry']]).sort('barrid','lag_feature_date')
    target=current.select('date','barrid','is').filter(pl.col('is').is_finite()).with_columns(
        pl.col('date').dt.offset_by('-60mo').alias('lag_anchor')).sort('barrid','lag_anchor')
    return target.join_asof(lag,left_on='lag_anchor',right_on='lag_feature_date',by='barrid',
        strategy='backward',tolerance='7d',check_sortedness=False).drop_nulls(
            ['is','lag_feature_date',*[f'{c}_lag' for c in [*L.REGRESSORS,'industry']]])


def fit_daily_snapshot(current, history, date, n_ind, min_obs=200, aligned=None):
    """Fit IS_d ~ X_(d-60mo), then forecast with X_d. No forward label used."""
    if not current.is_empty() and current['date'].unique().to_list()!=[date]:
        raise ValueError('Current features include future observations')
    anchor=lag_anchor(date)
    fit=align_daily_targets(current,history) if aligned is None else aligned
    if fit.is_empty():
        return None,None
    if (fit['lag_feature_date']>anchor).any() or fit['date'].unique().to_list()!=[date]:
        raise ValueError('Invalid aligned forecast labels/predictor dates')
    pred = current.filter(pl.col('in_universe').fill_null(False)).drop_nulls([*L.REGRESSORS,'industry']).filter(
        pl.all_horizontal([pl.col(c).is_finite() for c in L.REGRESSORS]))
    if fit.height<min_obs or pred.height<min_obs:
        return None, None
    x,y = L._design(fit,n_ind,'_lag'), fit['is'].to_numpy()
    beta,_,rank,_ = np.linalg.lstsq(x,y,rcond=None)
    k=len(L.REGRESSORS)
    present=x[:,k:].sum(axis=0)>0
    if rank != k+present.sum():
        raise ValueError(f'Rank-deficient daily forecast regression at {date}')
    beta[k:][~present]=beta[k:][present].mean()
    forecast=pred.with_columns(pl.Series('E_skew',L._design(pred,n_ind)@beta))
    e=forecast['E_skew']
    if not np.isfinite(e.std()) or e.std()<=0:
        raise ValueError(f'Degenerate daily forecast at {date}')
    forecast=forecast.with_columns(pl.Series('score',-(e-e.mean())/e.std())).select('date','barrid','E_skew','score')
    residual=y-x@beta
    audit={'date':date,'lag_anchor':anchor,'latest_lag_feature_date':fit['lag_feature_date'].max(),
        'oldest_lag_feature_date':fit['lag_feature_date'].min(),'n_fit':fit.height,'n_scored':pred.height,
        'rank':int(rank),'residual_variance':float(residual.var(ddof=1)),
        **{f'b_{name}':float(value) for name,value in zip(L.REGRESSORS,beta[:k])}}
    return forecast,audit


def fit_pooled_month(aligned,n_ind,min_obs=200):
    """One OLS of IS_d on X_(d-60mo) over all (stock, day) pairs of a month; same design as the daily fit."""
    if aligned.height<min_obs:
        return None
    if (aligned['lag_feature_date']>aligned['lag_anchor']).any():
        raise ValueError('Lagged predictors dated after their 60-month anchor')
    x,y=L._design(aligned,n_ind,'_lag'),aligned['is'].to_numpy()
    beta,_,rank,_=np.linalg.lstsq(x,y,rcond=None)
    k=len(L.REGRESSORS)
    present=x[:,k:].sum(axis=0)>0
    if rank!=k+present.sum():
        raise ValueError(f"Rank-deficient pooled regression in {aligned['date'].min():%Y-%m}")
    beta[k:][~present]=beta[k:][present].mean()
    return beta


def fama_macbeth_summary(coefs):
    """Standard Fama-MacBeth over monthly coefficients: mean, std, se = std/sqrt(n), t = mean/se."""
    rows=[]
    for name in L.REGRESSORS:
        b=coefs[f'b_{name}'].drop_nulls().to_numpy()
        n=len(b)
        if n<2:
            continue
        sd=float(b.std(ddof=1));se=sd/np.sqrt(n)
        rows.append({'regressor':name,'months':n,'mean':float(b.mean()),'std':sd,'se':se,
                     't_stat':float(b.mean()/se) if se>0 else float('nan'),'share_positive':float((b>0).mean())})
    return pl.DataFrame(rows)


def build_pooled(start,end,feature_dir,cache,n_ind):
    """Monthly pooled refits: month m's pooled coefficients forecast every day of month m+1 (no look-ahead)."""
    k=len(L.REGRESSORS);betas={};coef_rows=[]
    for year in range(start.year,end.year+1):
        current=pl.read_parquet(feature_dir/f'features_{year}.parquet').filter(pl.col('date').is_between(start,end))
        lower=lag_anchor(max(start,dt.date(year,1,1)))-dt.timedelta(days=7)
        upper=lag_anchor(min(end,dt.date(year,12,31)))
        paths=[feature_dir/f'features_{y}.parquet' for y in range(max(L.TRAIN_START.year,lower.year),upper.year+1)]
        if paths:
            history=pl.scan_parquet(paths).filter(pl.col('date').is_between(lower,upper)).collect()
            aligned=align_daily_targets(current,history).with_columns(pl.col('date').dt.truncate('1mo').alias('_month'))
            for (month,),g in sorted(aligned.partition_by('_month',as_dict=True).items()):
                beta=fit_pooled_month(g,n_ind)
                if beta is None:
                    continue
                betas[month]=beta
                coef_rows.append({'month':month,'n_obs':g.height,'n_days':g['date'].n_unique(),
                    'n_stocks':g['barrid'].n_unique(),**{f'b_{n}':float(v) for n,v in zip(L.REGRESSORS,beta[:k])}})
        pred_all=current.filter(pl.col('in_universe').fill_null(False)).drop_nulls([*L.REGRESSORS,'industry']).filter(
            pl.all_horizontal([pl.col(c).is_finite() for c in L.REGRESSORS]))
        frames=[]
        for (date,),pred in sorted(pred_all.partition_by('date',as_dict=True).items()):
            beta=betas.get((date.replace(day=1)-dt.timedelta(days=1)).replace(day=1))   # previous month's fit
            if beta is None or pred.height<200:
                continue
            e=pl.Series('E_skew',L._design(pred,n_ind)@beta)
            if not np.isfinite(e.std()) or e.std()<=0:
                raise ValueError(f'Degenerate pooled forecast at {date}')
            frames.append(pred.select('date','barrid').with_columns(e,(-(e-e.mean())/e.std()).alias('score')))
        if frames:
            pl.concat(frames).write_parquet(cache/f'signals_{year}.parquet')
            print(f'Monthly pooled forecasts {year}: {len(frames)} dates',flush=True)
        else:
            pl.DataFrame(schema={'date':pl.Date,'barrid':pl.String,'E_skew':pl.Float64,'score':pl.Float64}).write_parquet(
                cache/f'signals_{year}.parquet')
    if not coef_rows:
        raise ValueError('No monthly pooled regressions could be fitted')
    coefs=pl.DataFrame(coef_rows).sort('month')
    coefs.write_csv(cache/'pooled_monthly_coefficients.csv')
    fm=fama_macbeth_summary(coefs)
    fm.write_csv(cache/'fama_macbeth_pooled.csv')
    print(f'Fama-MacBeth over {coefs.height} monthly pooled regressions ({coefs["month"].min()} -> {coefs["month"].max()}):')
    print(fm)


def build(start,end,source,cache,rebuild=False,refit='daily',features=None):
    import sf_quant.data as sfd
    if start<L.TRAIN_START or end>L.TRAIN_END or start>end:
        raise ValueError('Daily forecasts must remain within 2000–2019')
    source,cache=Path(source),Path(cache)
    cache.mkdir(parents=True,exist_ok=True)
    if refit not in ('daily','monthly_pooled'):
        raise ValueError(f'Unknown refit: {refit}')
    # Features do not depend on the refit rule, so the pooled build can reuse the daily cache's feature files.
    feature_dir=Path(features) if features else cache/'features';feature_dir.mkdir(parents=True,exist_ok=True)
    specification={'version':VERSION,'horizon_months':60,'residual':'barra','centered':False,
        'moment_denominators':'N-1 and N-2','min_observations':L.MIN_FRAC*21*60,
        'initial_calendar_maturity':'five full years from training start before any realized IS estimate',
        'lag_alignment':'latest stock observation <= d-60 calendar months, at most 7 days stale',
        'refit':'daily cross-sectional regression, current realized IS_d on lagged X_(d-60mo)',
        'score':'negative z-score of E_skew, without an additional forecast clipping step',
        'momentum':'same completed-month characteristic as first stage: t-12..t-2',
        'source_panel':str((source/'panel.parquet').resolve()),
        'source_panel_mtime_ns':(source/'panel.parquet').stat().st_mtime_ns}
    if refit=='monthly_pooled':
        specification.update({'version':POOLED_VERSION,
            'refit':'monthly pooled cross-sectional regression: every (stock, day d) in month m, realized IS_d on '
                    'lagged X_(d-60mo); month m coefficients forecast each day of month m+1 with that day X_d',
            'inference':'Fama-MacBeth: each monthly coefficient vector is one time-series observation',
            'features':str(feature_dir.resolve())})
    manifest=cache/'signal_specification.json'
    if manifest.exists() and json.loads(manifest.read_text())!=specification and not rebuild:
        raise ValueError('Daily cache specification changed; pass --rebuild to refresh it')
    if rebuild:
        # Recompute every existing feature year too, avoiding mixed-definition caches.
        cached_years={int(p.stem.split('_')[-1]) for p in feature_dir.glob('features_*.parquet')}
    else:
        cached_years=set()
    momentum=monthly_momentum(L.read_training_parquet(source/'panel.parquet'))
    sectors=sfd.get_factor_names('sector')
    first_feature_year=max(L.TRAIN_START.year,start.year-6)
    years=sorted(set(range(first_feature_year,end.year+1))|cached_years)
    for year in years:
        path=feature_dir/f'features_{year}.parquet'
        if path.exists() and not rebuild:
            try:
                pl.scan_parquet(path).collect_schema()
                continue
            except Exception:
                print(f'Rebuilding incomplete feature partition {year}',flush=True)
        assets=sfd.load_assets(start=dt.date(max(L.TRAIN_START.year,year-5),1,1),
            end=dt.date(year,12,31),columns=['date','barrid','specific_return','specific_risk',
                'market_cap','predicted_beta','in_universe'])
        exp=sfd.load_exposures(start=dt.date(year,1,1),end=dt.date(year,12,31),
                              in_universe=True,columns=['date','barrid',*sectors])
        columns=[pl.col(c).fill_null(0) for c in sectors]
        industries=exp.select('date','barrid',pl.when(pl.max_horizontal(columns)>0)
            .then(pl.concat_list(columns).list.arg_max()).cast(pl.Int32).alias('industry'))
        features=daily_features(assets,industries,momentum,year)
        temporary=feature_dir/f'.features_{year}.parquet.tmp'
        features.write_parquet(temporary)
        temporary.replace(path)
        print(f'Daily features {year}: {features.height:,} rows',flush=True)
    manifest.write_text(json.dumps(specification,indent=2)+'\n')
    if refit=='monthly_pooled':
        build_pooled(start,end,feature_dir,cache,len(sectors))
    else:
        for year in range(start.year,end.year+1):
            current=pl.read_parquet(feature_dir/f'features_{year}.parquet').filter(pl.col('date').is_between(start,end))
            lower=lag_anchor(max(start,dt.date(year,1,1)))-dt.timedelta(days=7)
            upper=lag_anchor(min(end,dt.date(year,12,31)))
            paths=[feature_dir/f'features_{y}.parquet' for y in range(max(L.TRAIN_START.year,lower.year),upper.year+1)]
            frames,audits=[],[]
            if paths:
                history=pl.scan_parquet(paths).filter(pl.col('date').is_between(lower,upper)).collect()
                fits={d:g for (d,),g in align_daily_targets(current,history).partition_by('date',as_dict=True).items()}
                for (date,), group in sorted(current.partition_by('date',as_dict=True).items()):
                    if date not in fits:
                        continue
                    signal,audit=fit_daily_snapshot(group,None,date,len(sectors),aligned=fits[date])
                    if signal is not None:
                        frames.append(signal);audits.append(audit)
            if frames:
                pl.concat(frames).write_parquet(cache/f'signals_{year}.parquet')
                pl.DataFrame(audits).write_csv(cache/f'forecast_fits_{year}.csv')
                print(f'Daily forecast refits {year}: {len(audits)} dates',flush=True)
            else:
                pl.DataFrame(schema={'date':pl.Date,'barrid':pl.String,'E_skew':pl.Float64,'score':pl.Float64}).write_parquet(
                    cache/f'signals_{year}.parquet')
    (cache/'forecast_coverage.json').write_text(json.dumps({
        'built_start':str(start),'built_end':str(end),'signal_specification':specification},indent=2)+'\n')
    print(f'Daily cache ready: {cache}',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start',type=dt.date.fromisoformat,default=L.TRAIN_START)
    parser.add_argument('--end',type=dt.date.fromisoformat,default=L.TRAIN_END)
    parser.add_argument('--input',default=L.RESULTS_DIR)
    parser.add_argument('--cache',default=None,help='default: daily_signal_cache, or monthly_pooled_signal_cache')
    parser.add_argument('--refit',choices=['daily','monthly_pooled'],default='daily',
                        help='daily refits (original) or one pooled regression per month with Fama-MacBeth inference')
    parser.add_argument('--features',default=None,help='feature directory to reuse (default: <cache>/features)')
    parser.add_argument('--rebuild',action='store_true')
    args=parser.parse_args()
    cache=args.cache or str(DEFAULT_POOLED_CACHE if args.refit=='monthly_pooled' else DEFAULT_CACHE)
    build(args.start,args.end,args.input,cache,args.rebuild,args.refit,args.features)


if __name__=='__main__':
    main()
