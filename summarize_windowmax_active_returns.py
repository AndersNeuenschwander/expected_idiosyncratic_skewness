"""Plot active log returns by rebalance frequency and write unified statistics."""
from pathlib import Path
import numpy as np
import polars as pl
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path('results/train_2000_2019/active_backtest_windowmax_T60')
BOOKS=(('active','Active (unrestricted)'),('long_only','Long only'))
FREQUENCIES=(('daily',252),('weekly',52),('monthly',12))

def series(freq,book):
    data=pl.read_parquet(ROOT/f'{freq}_{book}'/'daily_returns.parquet')
    total=data.filter(pl.col('portfolio')=='total').select('date',pl.col('return').alias('rp'))
    bench=data.filter(pl.col('portfolio')=='benchmark').select('date',pl.col('return').alias('rb'))
    x=total.join(bench,on='date',validate='1:1').sort('date')
    if x.filter((pl.col('rp')<=-1)|(pl.col('rb')<=-1)).height:
        raise ValueError(f'Cannot log return <= -100% for {freq}/{book}')
    return x.with_columns((pl.col('rp').log1p()-pl.col('rb').log1p()).alias('active_log'))

summaries=[]
for freq,periods in FREQUENCIES:
    curves=[]
    fig,ax=plt.subplots(figsize=(11,6))
    for book,label in BOOKS:
        x=series(freq,book).with_columns(pl.col('active_log').cum_sum().alias('cumulative_active_log'))
        curves.append(x.select('date','rp','rb','active_log','cumulative_active_log').with_columns(pl.lit(book).alias('book')))
        ax.plot(x['date'],x['cumulative_active_log'],label=label,linewidth=1.4)
        a=x['active_log'].to_numpy(); wealth=np.exp(np.cumsum(a))
        peak=np.maximum.accumulate(np.r_[1.,wealth])[1:]
        dd=wealth/peak-1
        vol=float(np.std(a,ddof=1)*np.sqrt(periods)) if len(a)>1 else float('nan')
        mean=float(np.mean(a)*periods) if len(a) else float('nan')
        summaries.append({'frequency':freq,'book':book,'observations':len(a),
            'cumulative_active_log_return':float(np.sum(a)),'annualized_mean_active_log_return':mean,
            'annualized_active_log_volatility':vol,'annualized_information_ratio':mean/vol if vol>0 else None,
            'max_active_wealth_drawdown':float(np.min(dd)) if len(dd) else None})
    ax.axhline(0,color='black',linewidth=.7);ax.set(title=f'{freq.title()} rebalancing: cumulative active log returns',
        xlabel='Date',ylabel='Cumulative active log return');ax.legend();ax.grid(alpha=.2);fig.tight_layout()
    fig.savefig(ROOT/f'{freq}_active_log_returns_comparison.png',dpi=160);plt.close(fig)
    pl.concat(curves).write_csv(ROOT/f'{freq}_active_log_returns.csv')
pl.DataFrame(summaries).sort('frequency','book').write_csv(ROOT/'unified_active_return_summary.csv')
print(pl.DataFrame(summaries).sort('frequency','book'))
