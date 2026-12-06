"""Steps 1-2: monthly panel -> idiosyncratic moments -> expected skewness signal.

Outputs in results/:
  panel.parquet         one row per (barrid, month): sums of daily specific returns + month-end data
                        (T-independent; reused if present, delete it to rebuild)
  signal_T{T}.parquet   month, month_end, barrid, is, iv, iv_1m, mom, ..., E_skew, score, ret_next
  coefs_T{T}.parquet    month, n_fit, adj_r2, b_is, b_iv, b_mom, b_small, b_medium (Table 2 analogue)
  coefs_T{T}.csv        CSV copy of monthly coefficient/fitting summaries
  regression_coefficients_T{T}.csv  all terms, OLS/HC3 standard errors and t-statistics
  regression_residuals_T{T}.csv     per-stock fitted values and cross-sectional regression residuals
  regression_residual_distribution_T{T}.csv  monthly residual quantiles, standard deviation and RMSE
  ff3_sums.parquet      (--resid ff3) monthly cross-product sums of returns and FF3 factors, reused if present
With --resid ff3 the signal/coefs files are tagged T{T}_ff3 (skewness from FF3 residuals, as in the paper).

    python build_signal.py --T 60 24
    python build_signal.py --T 60 24 --resid ff3
"""

import argparse
from pathlib import Path

import polars as pl

import skew_lib as L


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--T", type=int, nargs="+", default=[60, 24], help="skewness horizons in months")
    parser.add_argument("--resid", choices=L.RESIDS, default="barra", help="idiosyncratic residual definition")
    parser.add_argument("--out", default=L.RESULTS_DIR)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    panel_path = out / "panel.parquet"
    if panel_path.exists():
        panel = L.read_training_parquet(panel_path)
    else:
        years = L.data_years("assets")
        if not years:
            raise RuntimeError("No asset files found for the 2000–2019 training period; check ROOT and DATABASE")
        print(f"building panel {years[0]}-{years[-1]}", flush=True)
        panel = L.build_panel(years[0], years[-1])
        panel.write_parquet(panel_path)
    print("panel", panel.shape, panel["month"].min(), "->", panel["month"].max(), flush=True)

    ff3 = None
    if args.resid == "ff3":
        ff3_path = out / "ff3_sums.parquet"
        if ff3_path.exists():
            ff3 = L.read_training_parquet(ff3_path)
        else:
            ff3 = L.ff3_sums(panel["month"].min().year, panel["month"].max().year)  # same years as the panel
            ff3.write_parquet(ff3_path)

    summaries = []
    for T in args.T:
        tg = L.tag(T, args.resid)
        moments = L.add_moments(panel, T, resid=args.resid, ff3=ff3)
        signal, coefs = L.expected_skew(moments, T, diagnostics_out=out, resid_name=args.resid)
        signal.write_parquet(out / f"signal_{tg}.parquet")
        coefs.write_parquet(out / f"coefs_{tg}.parquet")
        coefs.write_csv(out / f"coefs_{tg}.csv")
        summaries.append(pl.read_csv(out / f"regression_fama_macbeth_summary_{tg}.csv"))
        print(f"{tg}: signal {signal.shape}, {signal['month'].min()} -> {signal['month'].max()}", flush=True)

    pl.concat(summaries).write_csv(out / f"regression_fama_macbeth_summary_{args.resid}.csv")


if __name__ == "__main__":
    main()
