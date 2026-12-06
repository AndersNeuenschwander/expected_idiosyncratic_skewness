"""Cumulative monthly rank IC for daily T60 expected window-maximum forecasts."""
from pathlib import Path
import polars as pl
import sf_quant.performance as sfp
from sf_quant.schema.alpha_schema import AlphaSchema
from sf_quant.schema.returns_schema import SecurityRetSchema
from sf_quant.schema.ic_schema import ICSchema
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from unittest.mock import patch
import skew_lib as L
from return_factors import monthly_ff5


def main():
 import sf_quant.data as sfd
 root=Path(L.RESULTS_DIR)/'active_backtests_T60'/'daily_windowed_max_cache'
 out=Path(L.RESULTS_DIR)/'windowmax_cumulative_ic_2005_2019';out.mkdir(parents=True,exist_ok=True)
 files=sorted((root/'signals').glob('signals_*.parquet'))
 daily=pl.scan_parquet(files).with_columns(pl.col('date').dt.truncate('1mo').alias('month'))
 monthly=(daily.sort('date').group_by('month','barrid').agg(
  pl.col('date').last(),pl.col('E_window_max').last(),pl.col('score').last()).collect())
 panel=L.read_training_parquet(Path(L.RESULTS_DIR)/'panel.parquet')
 sample=monthly.join(panel.select('month','barrid','ret_next','predicted_beta'),on=['month','barrid'],how='inner')
 factors=monthly_ff5(sfd.load_fama_french(L.TRAIN_START,L.TRAIN_END))
 next_market=factors.select(pl.col('month').dt.offset_by('-1mo'),pl.col('market_return').alias('market_next'))
 sample=sample.join(next_market,on='month',how='left').with_columns(
  (pl.col('ret_next')-pl.col('predicted_beta')*pl.col('market_next')).alias('target'))
 sample=sample.filter(pl.col('month').is_between(L.TRAIN_START,pl.date(2019,12,1)) &
  (pl.col('month').dt.offset_by('1mo')<=L.TRAIN_END)&pl.col('E_window_max').is_finite()&pl.col('target').is_finite())
 rows=[]
 for sig,label in [('E_window_max','expected_window_max'),('score','negative_z_expected_window_max')]:
  data=sample.with_columns(pl.col('month').dt.offset_by('1mo').alias('date'))
  alpha=AlphaSchema.validate(data.select('date','barrid',pl.col(sig).alias('alpha')))
  rets=SecurityRetSchema.validate(data.select('date','barrid',
    (pl.col('target').rank(method='average').over('date')/pl.len().over('date')).alias('return')))
  raw=sfp.generate_alpha_ics(alpha,rets,method='rank',window=1).filter(pl.col('n')>=3).with_columns(pl.col('n').cast(pl.Int64))
  ic=ICSchema.validate(raw.sort('date'))
  ic=ic.with_columns(pl.col('ic').cum_sum().alias('cumulative_ic'),pl.lit(label).alias('signal'),
    pl.col('date').dt.offset_by('-1mo').alias('formation_month'))
  path=out/f'cumulative_rank_ic_{label}'
  ic.write_csv(path.with_suffix('.csv'))
  import sf_quant.performance.charts as charts
  original=charts.sns.lineplot
  def adapter(*args,data=None,**kwargs):
   if isinstance(data,pl.DataFrame): data=data.to_dict(as_series=False)
   return original(*args,data=data,**kwargs)
  with patch.object(charts.sns,'lineplot',adapter):
   sfp.generate_ic_chart(ICSchema.validate(ic.select('date','ic','n')),title=f'{label}: monthly rank IC, 2005–2019',ic_type='Rank',file_name=str(path.with_suffix('.png')))
  plt.close('all');rows.append(ic)
 pl.concat(rows).write_csv(out/'cumulative_rank_ic.csv')
 print(f'Saved cumulative rank IC plots and data to {out}')
if __name__=='__main__': main()
