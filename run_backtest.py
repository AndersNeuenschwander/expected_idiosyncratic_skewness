"""Step 5: monthly fund portfolios from the expected-skewness score.

Books (both: sum h = 0, beta'h = 0, ex-ante TE <= 5%, alpha = 0.05 * score * specific_risk):
  long_only   h >= -benchmark weight (the fund's mandate)
  long_short  no position limits (raw strength of the signal)

Writes results/: weights_T{T}_{book}.parquet, perf_T{T}_{book}.parquet, checks_T{T}_{book}.parquet,
factor_alpha_T{T}_{book}.csv. Run on a compute node (run_backtest.sbatch).

    python run_backtest.py --T 60 --book long_only
"""

import argparse
import datetime as dt
from pathlib import Path

import polars as pl

import skew_lib as L


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--T", type=int, default=60)
    parser.add_argument("--book", choices=["long_only", "long_short"], default="long_only")
    parser.add_argument("--max-gross", type=float, default=None, help="cap on sum |h| (long_short)")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()
    out, T, book = Path(args.out), args.T, args.book
    tag = f"T{T}_{book}"
    pl.Config.set_tbl_cols(20).set_tbl_width_chars(200)

    sig = pl.read_parquet(out / f"signal_T{T}.parquet")
    panel = pl.read_parquet(out / "panel.parquet")
    data = L.backtest_input(sig, panel)
    print(f"{tag}: {data['date'].n_unique()} monthly rebalances, ~{data.height // data['date'].n_unique():,} names each",
          flush=True)

    w_path = out / f"weights_{tag}.parquet"
    if w_path.exists():
        weights = pl.read_parquet(w_path)
    else:
        weights = L.backtest_path(data, long_only=book == "long_only", max_gross=args.max_gross, label=tag)
        weights.write_parquet(w_path)

    checks = L.post_checks(weights, data)
    checks.write_parquet(out / f"checks_{tag}.parquet")
    print("\npost-optimization checks (worst month):")
    print(checks.select(pl.col("sum_h").abs().max(), pl.col("beta_h").abs().max(),
                        pl.col("te").min().alias("te_min"), pl.col("te").max().alias("te_max"),
                        pl.col("min_fund_w").min()))

    perf = L.monthly_active(weights, data)
    perf.write_parquet(out / f"perf_{tag}.parquet")
    print("\nactive returns (monthly, annualized):")
    print(L.perf_summary(perf, ["gross", "net"]))
    print(perf.select(pl.col("turnover").mean().alias("avg_turnover"), pl.col("gross_lev").mean().alias("avg_gross_lev")))

    ff_path = out / "ff_monthly.parquet"
    ff = pl.read_parquet(ff_path) if ff_path.exists() else L.monthly_ff(
        data["date"].min(), data["date"].max() + dt.timedelta(days=40))
    fa = L.alpha_table(perf.select("month", "gross", "net"), ff, ["gross", "net"])
    fa.write_csv(out / f"factor_alpha_{tag}.csv")
    print("\nfactor alphas of active returns, % per month:")
    print(fa)


if __name__ == "__main__":
    main()
