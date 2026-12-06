"""Forecast daily T60 windowed maximum Barra return using average Fama-MacBeth coefficients.

Uses current daily first-stage characteristics and the trailing 60-calendar-month
maximum specific return observed as of the date 60 months earlier. Daily missing
lagged maxima are imputed with that date's cross-sectional median.
"""
import calendar, datetime as dt, json
from pathlib import Path
import numpy as np
import polars as pl
import skew_lib as L
from build_daily_skew import DEFAULT_CACHE

COEF=Path(L.RESULTS_DIR)/'windowed_max_idio_return'/'coefficients_T60_barra.csv'
OUT=Path(L.RESULTS_DIR)/'active_backtests_T60'/'daily_windowed_max_cache'


def lag_date(d):
    y=d.year-5
    return d.replace(year=y,day=min(d.day,calendar.monthrange(y,d.month)[1]))

def max_history(sfd,year):
    # To evaluate 60-month maxima at anchors in year-5, include 60 months before it.
    start=dt.date(year-10,1,1); end=dt.date(year-5,12,31)
    parts=[]
    for y in range(start.year,end.year+1):
        lo=max(start,dt.date(y,1,1));hi=min(end,dt.date(y,12,31))
        d=sfd.load_assets(lo,hi,columns=['date','barrid','specific_return'],in_universe=False)
        if d.height:
            d=d.with_columns((pl.col('specific_return')/100).alias('_eps'),
                pl.col('specific_return').is_finite().cast(pl.Int32).alias('_n')).sort('barrid','date')
            parts.append(d.select('date','barrid','_eps','_n'))
    daily=pl.concat(parts).sort('barrid','date')
    return daily.with_columns(
        pl.col('_eps').rolling_max_by('date',window_size='60mo',min_samples=1).over('barrid').alias('lagged_window_max'),
        pl.col('_n').rolling_sum_by('date',window_size='60mo').over('barrid').alias('window_n'))


def main():
    import sf_quant.data as sfd
    coef=pl.read_csv(COEF).group_by('term').agg(pl.col('coefficient').mean().alias('beta'))
    beta=dict(zip(coef['term'],coef['beta']))
    features=DEFAULT_CACHE/'features'
    OUT.mkdir(parents=True,exist_ok=True); sigdir=OUT/'signals';sigdir.mkdir(exist_ok=True)
    for year in range(2005,2020):
        feature_path=features/f'features_{year}.parquet'
        if not feature_path.exists(): raise FileNotFoundError(feature_path)
        cur=pl.read_parquet(feature_path).filter(pl.col('in_universe').fill_null(False))
        hist=max_history(sfd,year)
        cur=cur.with_columns(pl.col('date').map_elements(lag_date,return_dtype=pl.Date).alias('_anchor')).sort('barrid','_anchor')
        right=hist.select('barrid',pl.col('date').alias('_max_date'),'lagged_window_max','window_n').sort('barrid','_max_date')
        cur=cur.join_asof(right,left_on='_anchor',right_on='_max_date',by='barrid',strategy='backward',tolerance='7d',check_sortedness=False)
        # Robust cross-sectional median imputation for missing lag-window statistics.
        cur=cur.with_columns(pl.col('lagged_window_max').fill_null(pl.col('lagged_window_max').median().over('date')))
        value=np.zeros(cur.height)
        for term,col in [('b_is','is'),('b_iv','iv'),('b_mom','mom'),('b_small','small'),('b_medium','medium'),('b_lagged_window_max','lagged_window_max')]:
            value += beta.get(term,0.)*cur[col].fill_null(cur[col].median()).fill_nan(cur[col].median()).to_numpy()
        for term,b in beta.items():
            if term.startswith('b_industry_'):
                j=int(term.rsplit('_',1)[1]);value += b*(cur['industry'].to_numpy()==j)
        cur=cur.with_columns(pl.Series('E_window_max',value))
        cur=cur.filter(pl.col('E_window_max').is_finite()&pl.col('is').is_finite())
        cur=cur.with_columns((-(pl.col('E_window_max')-pl.col('E_window_max').mean().over('date'))/
             pl.col('E_window_max').std().over('date')).alias('score'))
        cur.select('date','barrid','E_window_max','score','is').write_parquet(sigdir/f'signals_{year}.parquet')
        print(f'{year}: {cur.height:,} forecasts',flush=True)
    spec={'version':'daily_windowed_max_T60_avg_fmb_v2','horizon_months':60,
        'coefficients':str(COEF),'coefficient_aggregation':'unweighted monthly Fama-MacBeth coefficient means',
        'predictors':'daily current is, iv, mom, size dummies, industry dummies and trailing max specific return at d-60mo',
        'missing_lagged_max':'cross-sectional median by date','score':'negative cross-sectional z-score of expected window maximum',
        'prior_data':'loaded from ten calendar years before each forecast year as needed'}
    (OUT/'signal_specification.json').write_text(json.dumps(spec,indent=2)+'\n')
    print(f'Cache written to {OUT}')
if __name__=='__main__': main()
