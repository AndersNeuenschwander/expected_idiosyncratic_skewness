"""Copy the aggregated results that results_overview.ipynb shows into results_snapshot/ (committed to GitHub).

Run on Fulton from the repo root after the jobs have finished:   .venv/bin/python export_results_snapshot.py
Only portfolio- and regression-level outputs are copied. Stock-level CRSP/Barra data (signals, positions, optimizer
inputs, per-stock forecasts) stay on Fulton: the repo is public and those data are licensed. The two notebook tables
that need stock-level inputs (monthly correlation with Boyer's forecasts, market-excess regressions) are computed
here and saved as summaries. The notebook reads results_snapshot/ when the live results folders are absent.
"""
import shutil
from pathlib import Path

import polars as pl

from results_tables import market_excess, predskew_by_month

SNAP = Path("results_snapshot")
BOYER = Path("boyer_replication/results")
RES = Path("results/train_2000_2019")
REG = ["summary_barra_common_sectors.csv", "predskew_comparison_summary.csv", "return_regression_summary.csv",
       "monthly_return_coefficients.csv", "quintile_backtest_summary.csv", "monthly_quintile_returns.csv",
       "summary_model4.csv", "signal_cache/signal_specification.json", "signal_cache/coverage.csv"]
BACKTEST_FILES = ["performance_summary.csv", "tracking_error_summary.csv", "daily_returns.parquet", "optimizer_checks.csv"]
COPIES = {
    BOYER: SNAP / "boyer",
    BOYER / "model4": SNAP / "boyer/model4",
    BOYER / "model6_2000_2019": SNAP / "boyer/model6_2000_2019",
}
CACHES = {RES / "active_backtests_T60/daily_signal_cache": (SNAP / "daily_signal_cache", ["forecast_fits_*.csv", "forecast_coverage.json"]),
          RES / "active_backtests_T60/monthly_pooled_signal_cache": (SNAP / "pooled_signal_cache",
                                                                      ["pooled_monthly_coefficients.csv", "fama_macbeth_pooled.csv"])}
BACKTESTS = {"active_backtest_results_T60_price5_russell": "T60_price5_russell",
             "active_backtest_results_T60_monthly_pooled": "T60_monthly_pooled",
             "active_backtest_results_ff3_model4": "ff3_model4"}


def copy(src: Path, dst: Path) -> None:
    if src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"  {dst}")


if __name__ == "__main__":
    shutil.rmtree(SNAP, ignore_errors=True)
    for src, dst in COPIES.items():
        for f in REG:
            copy(src / f, dst / f)
        if (src / "expected_skew_next_month_returns.parquet").exists():
            market_excess(src / "expected_skew_next_month_returns.parquet").write_csv(dst / "market_excess_summary.csv")
            print(f"  {dst / 'market_excess_summary.csv'}")
    if (BOYER / "predskew_comparison_matches.parquet").exists():
        predskew_by_month(pl.read_parquet(BOYER / "predskew_comparison_matches.parquet")).write_csv(SNAP / "boyer/predskew_monthly_corr.csv")
    for src, (dst, patterns) in CACHES.items():
        for pattern in patterns:
            for f in sorted(src.glob(pattern)):
                copy(f, dst / f.name)
    for name, short in BACKTESTS.items():
        for folder in sorted((RES / name).glob("*_*")):
            for f in BACKTEST_FILES:
                copy(folder / f, SNAP / "backtests" / short / folder.name / f)
    size = sum(f.stat().st_size for f in SNAP.rglob("*") if f.is_file())
    print(f"results_snapshot/: {sum(1 for f in SNAP.rglob('*') if f.is_file())} files, {size / 1e6:.1f} MB")
