"""First-stage forecasts of future-window maximum daily Barra specific return.

For horizon T, the target at month t is the maximum daily specific return observed
for a stock over t-T+1 through t. Each monthly cross-section regresses that target
on the original BM&V characteristics dated t-T, then applies coefficients to the
characteristics at t to forecast the following T-month window's maximum.
"""
import argparse
from pathlib import Path
import numpy as np
import polars as pl
import skew_lib as L


def max_idio_target(first_year,last_year,T):
    import sf_quant.data as sfd
    chunks=[]
    for year in range(first_year,last_year+1):
        d=sfd.load_assets(L.TRAIN_START.replace(year=year),L.TRAIN_END.replace(year=year),
                          columns=['date','barrid','specific_return'])
        if d.is_empty(): continue
        chunks.append(d.with_columns(pl.col('date').dt.truncate('1mo').alias('month'))
            .group_by('barrid','month').agg((pl.col('specific_return')/100).max().alias('_monthly_max_idio')))
        print(f'Loaded max idiosyncratic returns for {year}',flush=True)
    monthly=pl.concat(chunks).sort('barrid','month')
    return monthly.with_columns(pl.col('_monthly_max_idio').rolling_max_by(
        'month',window_size=f'{T}mo',min_samples=T).over('barrid').alias('max_idio_return_T'))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--T',type=int,nargs='+',default=[12,24,60])
    ap.add_argument('--out',default='results/train_2000_2019/windowed_max_idio_return')
    args=ap.parse_args(); out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    panel_path=Path(L.RESULTS_DIR)/'panel.parquet'
    panel=L.read_training_parquet(panel_path) if panel_path.exists() else L.build_panel(2000,2019)
    if not panel_path.exists(): panel.write_parquet(panel_path)
    for T in args.T:
        target=max_idio_target(2000,2019,T)
        p=L.add_moments(panel,T).join(target.select('barrid','month','max_idio_return_T'),
                                       on=['barrid','month'],how='left')
        n_ind=int(p['industry'].max())+1; coef_rows=[];dist_rows=[];predictions=[]
        lag_cols=[*L.REGRESSORS,'industry','in_universe']
        lagged=p.select('barrid',pl.col('month').dt.offset_by(f'{T}mo'),
            *[pl.col(c).alias(c+'_lag') for c in lag_cols],
            pl.col('max_idio_return_T').alias('max_idio_return_T_lag'))
        fits=(p.select('barrid','month','max_idio_return_T').join(lagged,on=['barrid','month'],how='inner')
            .filter(pl.col('in_universe_lag')).drop_nulls(['max_idio_return_T','max_idio_return_T_lag',*[c+'_lag' for c in L.REGRESSORS],'industry_lag']))
        pred=p.filter(pl.col('in_universe')&pl.col('alive')).drop_nulls(['max_idio_return_T',*L.REGRESSORS,'industry'])
        fit_by_month={m:g for (m,),g in fits.partition_by('month',as_dict=True).items()}
        for (month,),g in sorted(pred.partition_by('month',as_dict=True).items()):
            f=fit_by_month.get(month)
            if f is None or f.height<200: continue
            X=np.column_stack([L._design(f,n_ind,'_lag'),f['max_idio_return_T_lag'].to_numpy()]); y=f['max_idio_return_T'].to_numpy()
            beta,_,rank,_=np.linalg.lstsq(X,y,rcond=None)
            if rank<X.shape[1]: continue
            resid=y-X@beta; pred_y=np.column_stack([L._design(g,n_ind),g['max_idio_return_T'].to_numpy()])@beta
            predictions.append(g.select('month','month_end','barrid','is','iv','mom','market_cap','in_universe')
                .with_columns(pl.Series('predicted_window_max_idio_return',pred_y),pl.Series('realized_window_max_idio_return',g['max_idio_return_T'])))
            coef_rows.extend({'month':month,'horizon_months':T,'term':f'b_{name}','coefficient':float(v),
                              'n_fit':len(y),'rank':int(rank)} for name,v in zip([*L.REGRESSORS,*[f'industry_{i}' for i in range(n_ind)],'lagged_window_max'],beta))
            dist_rows.append({'month':month,'horizon_months':T,'n_fit':len(y),'rank':int(rank),
                'residual_mean':float(resid.mean()),'residual_variance':float(resid.var(ddof=1)),
                'residual_std':float(resid.std(ddof=1)),'rmse':float(np.sqrt(np.mean(resid**2)))})
        if not predictions: raise ValueError(f'No full-rank regression predictions for T={T}')
        tag=f'T{T}_barra'
        pl.concat(predictions).sort('month','barrid').write_parquet(out/f'forecast_{tag}.parquet')
        pl.DataFrame(coef_rows).write_csv(out/f'coefficients_{tag}.csv')
        pl.DataFrame(dist_rows).write_csv(out/f'residual_summary_{tag}.csv')
        print(f'T{T}: {len(dist_rows)} monthly cross-sections saved',flush=True)

if __name__=='__main__': main()
