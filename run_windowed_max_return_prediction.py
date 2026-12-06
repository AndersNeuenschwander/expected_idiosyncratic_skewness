"""Second-stage tests of expected windowed maximum idiosyncratic return."""
import argparse, shutil
from pathlib import Path
import numpy as np
import polars as pl
import statsmodels.api as sm
import skew_lib as L
from return_factors import prepare_inputs, LOADING_NAMES


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--T',type=int,nargs='+',default=[12,24,60])
    ap.add_argument('--max-input',default='results/train_2000_2019/windowed_max_idio_return')
    ap.add_argument('--skew-input',default='results/train_2000_2019/first_stage_russell_price5')
    ap.add_argument('--out',default='results/train_2000_2019/return_prediction_windowed_max')
    a=ap.parse_args(); out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    panel=Path(L.RESULTS_DIR)/'panel.parquet'
    if not panel.exists(): raise FileNotFoundError(panel)
    all_monthly=[];all_coefs=[]
    models={
      'wm_only':['expected_wm'], 'is_only':['E_skew'],
      'wm_and_is':['expected_wm','E_skew'],
      'ff5_momentum':['__FF__'], 'wm_ff5_momentum':['expected_wm','__FF__'],
      'wm_is_ff5_momentum':['expected_wm','E_skew','__FF__']}
    for T in a.T:
        wm=pl.read_parquet(Path(a.max_input)/f'forecast_T{T}_barra.parquet').select(
            'month','month_end','barrid','is','iv','mom','market_cap',
            pl.col('predicted_window_max_idio_return').alias('expected_wm'))
        sk=pl.read_parquet(Path(a.skew_input)/f'signal_T{T}.parquet').select(
            'month','barrid','E_skew','ret_next','predicted_beta')
        stage=out/f'_stage_T{T}';stage.mkdir(exist_ok=True);shutil.copy2(panel,stage/'panel.parquet')
        wm.join(sk,on=['month','barrid'],how='inner').write_parquet(stage/f'signal_T{T}.parquet')
        enriched,factors=prepare_inputs(stage,out,[T]);g=enriched[T].with_columns(
            (pl.col('ret_next')-pl.col('predicted_beta')*pl.col('market_return_next')).alias('excess_market_return'))
        for model,spec in models.items():
            features=([v for v in spec if v!='__FF__']+(LOADING_NAMES if '__FF__' in spec else []))
            for (month,),sub in sorted(g.partition_by('month',as_dict=True).items()):
                obs=sub.filter(pl.all_horizontal([pl.col(c).is_finite() for c in ['excess_market_return',*features]]))
                if obs.height<100: continue
                X=np.column_stack([np.ones(obs.height),obs.select(features).to_numpy()]);y=obs['excess_market_return'].to_numpy()
                if np.linalg.matrix_rank(X)<X.shape[1]: continue
                fit=sm.OLS(y,X).fit()
                all_monthly.append({'horizon_months':T,'model':model,'formation_month':month,
                    'n_fit':obs.height,'adj_r2':fit.rsquared_adj,'residual_variance':fit.resid.var(ddof=1)})
                all_coefs.extend({'horizon_months':T,'model':model,'formation_month':month,'term':term,
                    'coefficient':float(value)} for term,value in zip(['intercept',*features],fit.params))
        print(f'T{T}: fit complete',flush=True)
    monthly=pl.DataFrame(all_monthly);coefs=pl.DataFrame(all_coefs)
    monthly.write_csv(out/'monthly_regressions.csv');coefs.write_csv(out/'monthly_coefficients.csv')
    summaries=[]
    for (T,model,term),g in coefs.partition_by('horizon_months','model','term',as_dict=True).items():
        x=g.sort('formation_month')['coefficient'].to_numpy()
        if len(x)<2: continue
        fit=sm.OLS(x,np.ones((len(x),1))).fit(cov_type='HAC',cov_kwds={'maxlags':min(T-1,len(x)-1),'use_correction':True})
        m=monthly.filter((pl.col('horizon_months')==T)&(pl.col('model')==model))
        summaries.append({'horizon_months':T,'model':model,'term':term,'months':len(x),
            'mean_coefficient':float(x.mean()),'t_mean_hac':float(fit.tvalues[0]),
            'mean_adj_r2':float(m['adj_r2'].mean()),'mean_residual_variance':float(m['residual_variance'].mean())})
    pl.DataFrame(summaries).write_csv(out/'fama_macbeth_summary.csv')
    print(f'Wrote second-stage output to {out}')
if __name__=='__main__': main()
