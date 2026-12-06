"""Persist native sf-quant backtest charts plus auditable position/wealth summaries."""
from pathlib import Path
from unittest.mock import patch

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import polars as pl
import sf_quant.performance as sfp
import sf_quant.performance.charts as native_charts


def save_reports(folder,returns,checks,trades,title):
    folder=Path(folder)
    lineplot=native_charts.sns.lineplot
    def compatible_lineplot(*args,**kwargs):
        if args and isinstance(args[0],pl.DataFrame):
            args=(args[0].to_dict(as_series=False),*args[1:])
        elif isinstance(kwargs.get('data'),pl.DataFrame):
            kwargs['data']=kwargs['data'].to_dict(as_series=False)
        return lineplot(*args,**kwargs)
    initial=trades['execution_date'].min()
    plot_returns=pl.concat([pl.DataFrame({'date':[initial]*3,'portfolio':['total','benchmark','active'],
                                         'return':[0.,0.,0.]}),returns]).sort('date','portfolio')
    growth=plot_returns.with_columns((1+pl.col('return')).cum_prod().over('portfolio').alias('wealth'))
    wealth=growth.pivot(on='portfolio',index='date',values='wealth').sort('date').with_columns(
        (pl.col('total')/pl.col('benchmark')-1).alias('relative_wealth_return'))
    wealth.write_csv(folder/'cumulative_wealth.csv')
    total=plot_returns.filter(pl.col('portfolio')=='total').select('date','return')
    drawdown=sfp.generate_drawdown_from_returns(total)
    drawdown.write_csv(folder/'total_drawdown.csv')
    with patch.object(native_charts.sns,'lineplot',compatible_lineplot):
        sfp.generate_multi_returns_chart(plot_returns,title=title,subtitle='Gross daily returns',
                                         file_name=str(folder/'cumulative_returns.png'))
        plt.close('all')
        sfp.generate_drawdown_chart(drawdown,title=f'{title}: total drawdown',file_name=str(folder/'drawdown.png'))
        plt.close('all')
    active=returns.filter(pl.col('portfolio')=='active').sort('date').with_columns(
        (pl.col('return').rolling_std(63)*252**.5).alias('rolling_annualized_te'))
    active.write_csv(folder/'rolling_tracking_error.csv')
    fig,ax=plt.subplots(figsize=(10,5))
    ax.plot(active['date'],active['rolling_annualized_te']*100,label='63-session realized TE')
    ax.axhline(5,color='red',linestyle='--',label='5% ex-ante target')
    ax.set(title=f'{title}: tracking error',ylabel='Annualized TE (%)');ax.legend();fig.tight_layout()
    fig.savefig(folder/'tracking_error.png');plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,5))
    ax.plot(trades['execution_date'],trades['turnover_total_l1'])
    ax.set(title=f'{title}: turnover',ylabel='Sum of absolute total-weight trades');fig.tight_layout()
    fig.savefig(folder/'turnover.png');plt.close(fig)
    position_files=sorted((folder/'positions').glob('daily_positions_*.parquet'))
    if position_files:
        exposure=(pl.scan_parquet(position_files).group_by('date').agg(
            pl.col('total_weight').abs().sum().alias('gross_total_weight'),
            pl.col('active_weight').abs().sum().alias('gross_active_weight'),
            pl.col('total_weight').sum().alias('net_total_weight'),
            pl.col('active_weight').sum().alias('net_active_weight'),
            (pl.col('total_weight').abs()>1e-10).sum().alias('held_names'))
            .sort('date').collect())
        exposure.write_csv(folder/'daily_exposures.csv')
        with patch.object(native_charts.sns,'lineplot',compatible_lineplot):
            sfp.generate_leverage_chart(exposure.select('date',pl.col('gross_total_weight').alias('leverage')),
                title=f'{title}: total gross leverage',file_name=str(folder/'leverage.png'))
            plt.close('all')
    checks.write_csv(folder/'optimizer_checks.csv')
