"""Steps 3-4: replication tests (paper Tables 1-3) and signal ICs.

Reads results/signal_T{T}.parquet and coefs_T{T}.parquet. Writes results/:
  sorts_T{T}.parquet      month, model, weighting, q1..q5, spread
  alphas_T{T}.csv         mean / CAPM / FF3 / FF5+MOM alphas per quintile and spread
  ics_T{T}.parquet        month, signal, ic, n
  ff_monthly.parquet      monthly factor returns (reused by run_backtest.py)

    python run_tests.py --T 60
"""

import argparse
import datetime as dt
from pathlib import Path

import polars as pl

import skew_lib as L


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--T", type=int, default=60)
    parser.add_argument("--resid", choices=L.RESIDS, default="barra", help="which signal (tag T{T} or T{T}_ff3)")
    parser.add_argument("--input", default=L.RESULTS_DIR)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    source, T = Path(args.input), args.T
    out = Path(args.out) if args.out else source / ("return_prediction_market_adjusted" if args.resid == "barra" else "return_prediction_ff3_legacy")
    if out.resolve() == source.resolve():
        parser.error("--out must differ from the first-stage input directory")
    out.mkdir(parents=True, exist_ok=True)
    if args.resid == "barra":
        from run_return_prediction import run
        run([T], source, out)
        return
    tg = L.tag(T, args.resid)
    pl.Config.set_tbl_cols(20).set_tbl_width_chars(200)

    sig = L.read_training_parquet(source / f"signal_{tg}.parquet")
    coefs = L.read_training_parquet(source / f"coefs_{tg}.parquet")

    print(f"\n=== {tg}: moments (paper Table 1: median is 0.549, corr(is, iv) 0.356) ===")
    print(sig.select(pl.col("is").median().alias("median_is"), pl.col("iv").median().alias("median_iv"),
                     pl.corr("is", "iv").alias("corr_is_iv"), pl.corr("is", "iv_1m").alias("corr_is_iv1m"),
                     pl.corr("E_skew", "iv_1m").alias("corr_E_iv1m"), pl.corr("E_skew", "is").alias("corr_E_is")))

    print("\n=== skewness regressions (paper Table 2 model 6 signs: is +, iv +, mom -, small +, medium +) ===")
    b = [c for c in coefs.columns if c.startswith("b_")]
    print(coefs.select(pl.len().alias("months"), pl.col("n_fit").mean(), pl.col("adj_r2").mean(),
                       *[pl.col(c).mean() for c in b]))
    print("share of months with that sign:",
          coefs.select([(pl.col(c).sign() == pl.col(c).mean().sign()).mean().round(2).alias(c) for c in b]))

    # factors through the month after the last signal (returns are realized in month t+1).
    # Reuse the cache only if it covers this T's window (T=24 starts years before T=60).
    ff_path = out / "ff_monthly.parquet"
    start, end = sig["month_end"].min(), sig["month_end"].max() + dt.timedelta(days=40)
    ff = L.read_training_parquet(ff_path) if ff_path.exists() else None
    if ff is None or ff["month"].min() > sig["month"].min():
        ff = L.monthly_ff(start, end)
        ff.write_parquet(ff_path)

    sorts, tables = [], []
    for model, col in [("expected_skew", "E_skew"), ("lagged_skew_only", "is")]:
        for vw in (True, False):
            q = L.quintile_sorts(sig, col, value_weighted=vw)
            tag = f"{model}/{'VW' if vw else 'EW'}"
            sorts.append(q.with_columns(pl.lit(model).alias("model"), pl.lit("VW" if vw else "EW").alias("weighting")))
            t = L.alpha_table(q, ff, ["q1", "q2", "q3", "q4", "q5", "spread"]).with_columns(pl.lit(tag).alias("sort"))
            tables.append(t)
            print(f"\n=== {tag} quintiles, % per month (paper VW expected skew: q1-q5 0.67 raw, 1.00 FF3) ===")
            print(t.drop("sort"))
    pl.concat(sorts, how="diagonal").write_parquet(out / f"sorts_{tg}.parquet")
    pl.concat(tables).write_csv(out / f"alphas_{tg}.csv")

    sig = L.residualize(sig, "score", "iv_1m", "score_ex_ivol")
    ics = []
    for col in ["score", "score_ex_ivol"]:
        ic = L.monthly_ic(sig, col)
        ics.append(ic.with_columns(pl.lit(col).alias("signal")))
        print(f"\nmonthly rank IC, {col}: {L.ic_stats(ic)}")
    pl.concat(ics).write_parquet(out / f"ics_{tg}.parquet")



if __name__ == "__main__":
    main()
