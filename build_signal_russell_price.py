"""Rerun first-stage expected-skew regressions using Russell/$5 lagged predictors.

Outputs are isolated in results/train_2000_2019/first_stage_russell_price5 by default.
"""
import argparse
from pathlib import Path
import polars as pl
import skew_lib as L


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--T',type=int,nargs='+',default=[12,24,60])
    ap.add_argument('--resid',choices=L.RESIDS,default='barra')
    ap.add_argument('--out',default='results/train_2000_2019/first_stage_russell_price5')
    args=ap.parse_args(); out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    base=Path(L.RESULTS_DIR)/'panel.parquet'
    panel=L.read_training_parquet(base) if base.exists() else L.build_panel(2000,2019)
    if not base.exists():
        base.parent.mkdir(parents=True,exist_ok=True); panel.write_parquet(base)
    import sf_quant.data as sfd
    snapshots=sfd.load_assets(L.TRAIN_START,L.TRAIN_END,
        columns=['date','barrid','price','russell_1000','russell_2000'],in_universe=False)
    eligibility=(snapshots.with_columns(pl.col('date').dt.truncate('1mo').alias('month'))
        .sort('barrid','month','date').group_by('barrid','month').agg(
            pl.col('price').last().alias('predictor_price'),
            pl.col('russell_1000').last().alias('predictor_r1000'),
            pl.col('russell_2000').last().alias('predictor_r2000'))
        .with_columns(((pl.col('predictor_price')>5)&
            (pl.col('predictor_r1000').fill_null(False)|pl.col('predictor_r2000').fill_null(False)))
            .alias('predictor_eligible')))
    panel=panel.join(eligibility,on=['barrid','month'],how='left').with_columns(
        pl.col('predictor_eligible').fill_null(False))
    ff3=None
    if args.resid=='ff3':
        fpath=Path(L.RESULTS_DIR)/'ff3_sums.parquet'
        ff3=L.read_training_parquet(fpath) if fpath.exists() else L.ff3_sums(2000,2019)
        if not fpath.exists(): ff3.write_parquet(fpath)
    summaries=[]
    for T in args.T:
        moments=L.add_moments(panel,T,resid=args.resid,ff3=ff3)
        signal,coefs=L.expected_skew(moments,T,diagnostics_out=out,resid_name=args.resid,
                                     fit_filter_col='predictor_eligible')
        tag=L.tag(T,args.resid)
        signal.write_parquet(out/f'signal_{tag}.parquet')
        coefs.write_parquet(out/f'coefs_{tag}.parquet');coefs.write_csv(out/f'coefs_{tag}.csv')
        summary=out/f'regression_fama_macbeth_summary_{tag}.csv'
        if summary.exists(): summaries.append(pl.read_csv(summary))
    if summaries: pl.concat(summaries).write_csv(out/f'regression_fama_macbeth_summary_{args.resid}.csv')
    print(f'Wrote Russell 1000/2000, price > $5 predictor-sample regressions to {out}')

if __name__=='__main__': main()
