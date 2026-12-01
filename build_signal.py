"""Steps 1-2: monthly panel -> idiosyncratic moments -> expected skewness signal.

Outputs in results/:
  panel.parquet         one row per (barrid, month): sums of daily specific returns + month-end data
                        (T-independent; reused if present, delete it to rebuild)
  signal_T{T}.parquet   month, month_end, barrid, is, iv, iv_1m, mom, ..., E_skew, score, ret_next
  coefs_T{T}.parquet    month, n_fit, adj_r2, b_is, b_iv, b_mom, b_small, b_medium (Table 2 analogue)

    python build_signal.py --T 60 24
"""

import argparse
from pathlib import Path

import polars as pl

import skew_lib as L


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--T", type=int, nargs="+", default=[60, 24], help="skewness horizons in months")
    parser.add_argument("--out", default="results")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    panel_path = out / "panel.parquet"
    if panel_path.exists():
        panel = pl.read_parquet(panel_path)
    else:
        years = L.data_years("assets")
        print(f"building panel {years[0]}-{years[-1]}", flush=True)
        panel = L.build_panel(years[0], years[-1])
        panel.write_parquet(panel_path)
    print("panel", panel.shape, panel["month"].min(), "->", panel["month"].max(), flush=True)

    for T in args.T:
        moments = L.add_moments(panel, T)
        signal, coefs = L.expected_skew(moments, T)
        signal.write_parquet(out / f"signal_T{T}.parquet")
        coefs.write_parquet(out / f"coefs_T{T}.parquet")
        print(f"T={T}: signal {signal.shape}, {signal['month'].min()} -> {signal['month'].max()}", flush=True)


if __name__ == "__main__":
    main()
