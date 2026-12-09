"""Monthly fund backtest of the CRSP FF3 model-4 expected-skewness signal, July 1995 - December 2019.

Same optimizer, timing and simulation as run_active_backtest.py (Andy's active_backtest functions): forecast at the
month's last close, optimize and execute at the next close with that day's Barra risk model and benchmark, 5% TE,
zero active beta, sum h = 0; long_only adds h + b >= 0. Gross returns.

  --book active --chunk 3      optimize months 36..47 (one Slurm array task)
  --finalize                   simulate returns and write reports once all chunks exist
Output: results/train_2000_2019/active_backtest_results_ff3_model4/monthly_{active,long_only}/
"""
import argparse
import datetime as dt
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import polars as pl

from active_backtest import BOOKS, TARGET_TE, optimizer_input, optimize_snapshot, rebalance_schedule, simulate_interval_returns
from project_config import RESULTS_DIR, configure_data

SIGNALS = Path("boyer_replication/results/model4/signal_cache")
OUT = Path(RESULTS_DIR) / "active_backtest_results_ff3_model4"
START, END = dt.date(1995, 7, 1), dt.date(2019, 12, 31)


def schedule_for(signals):
    import sf_quant.data as sfd
    dates = sfd.load_assets(START, END, columns=["date"], in_universe=True)["date"].unique().sort().to_list()
    return rebalance_schedule(dates, "monthly", 1).filter(pl.col("signal_date").is_in(signals["date"].unique().to_list()))


def resilient(original):
    import cvxpy as cp
    def solve(problem, *a, **k):
        try:
            return original(problem, *a, **k)
        except cp.error.SolverError:
            try:
                return original(problem, solver="CLARABEL", max_iter=1000, tol_gap_abs=1e-8, tol_gap_rel=1e-8, tol_feas=1e-8)
            except cp.error.SolverError:
                return original(problem, solver="SCS", eps=1e-6, max_iters=100000)
    return solve


def optimize_chunk(book, chunk, size):
    import cvxpy as cp
    import sf_quant.data as sfd
    signals = pl.read_parquet(sorted(SIGNALS.glob("signals_*.parquet")))
    schedule = schedule_for(signals)
    lo, hi = chunk * size, min((chunk + 1) * size, schedule.height)
    if lo >= schedule.height:
        print(f"chunk {chunk} starts beyond {schedule.height} months; nothing to do"); return
    groups = {d: g for (d,), g in signals.partition_by("date", as_dict=True).items()}
    weights, audits, inputs = [], [], []
    for row in schedule.slice(lo, hi - lo).iter_rows(named=True):
        sig_d, exe = row["signal_date"], row["execution_date"]
        assets = sfd.load_assets_by_date(exe, in_universe=False, columns=[
            "date", "barrid", "predicted_beta", "specific_risk", "price", "russell_1000", "russell_2000"])
        bench = sfd.load_benchmark(exe, exe)
        forecast = groups[sig_d].select("barrid", "E_skew", "score", "forecast_asof").with_columns(pl.lit(exe).alias("date"))
        data = optimizer_input(exe, assets, bench, forecast)
        # Barra Russell flags may be missing early in the sample; then eligibility is price > $5 only.
        russell_known = data.select(pl.col("russell_1000").is_not_null().any() | pl.col("russell_2000").is_not_null().any()).item()
        if not russell_known:
            data = data.with_columns((pl.col("price").is_finite() & (pl.col("price") > 5.)).fill_null(False).alias("eligible"))
        X = sfd.construct_factor_model_components(exe, data["barrid"].to_list())
        with patch.object(cp.Problem, "solve", resilient(cp.Problem.solve)):
            w, audit = optimize_snapshot(data, X, book)
        audit.update(signal_date=sig_d, eligibility="price>5 & russell" if russell_known else "price>5 (no russell flags)")
        weights.append(w.with_columns(pl.lit(sig_d).alias("date"), pl.lit(exe).alias("execution_date")))
        audits.append(audit); inputs.append(data)
        print(f"{book} {sig_d}: TE {audit['annualized_ex_ante_te']:.4f}, scored {audit['scored_names']}/{audit['benchmark_names']}", flush=True)
    shard = OUT / f"monthly_{book}" / "optimization_shards"; shard.mkdir(parents=True, exist_ok=True)
    pl.concat(weights).write_parquet(shard / f"weights_{chunk:03d}.parquet")
    pl.concat(inputs, how="diagonal_relaxed").write_parquet(shard / f"inputs_{chunk:03d}.parquet")
    pl.DataFrame(audits).write_csv(shard / f"checks_{chunk:03d}.csv")


def summary(returns, periods):
    rows = []
    for name in ["active", "benchmark", "total"]:
        r = returns.filter(pl.col("portfolio") == name)["return"]
        mean, vol = r.mean() * periods, r.std() * periods ** .5
        rows.append({"Portfolio": name.title(), "Count": r.len(), "Mean Return (%)": round(100 * mean, 2),
                     "Volatility (%)": round(100 * vol, 2), "Total Return (%)": round(100 * ((1 + r).product() - 1), 2),
                     "Sharpe": round(mean / vol, 2)})
    return pl.DataFrame(rows)


def finalize():
    import sf_quant.data as sfd
    from backtest_reporting import save_reports
    signals = pl.read_parquet(sorted(SIGNALS.glob("signals_*.parquet")))
    full = schedule_for(signals)
    for book in BOOKS:
        folder = OUT / f"monthly_{book}"; shard = folder / "optimization_shards"
        orders = pl.concat([pl.read_parquet(p) for p in sorted(shard.glob("weights_*.parquet"))]).sort("date")
        checks = pl.concat([pl.read_csv(p, try_parse_dates=True) for p in sorted(shard.glob("checks_*.csv"))]).sort("signal_date")
        schedule = full.filter(pl.col("signal_date").is_in(orders["date"].unique().to_list()))
        missing = full.height - schedule.height
        if missing:
            print(f"WARNING {book}: {missing} of {full.height} months have no optimization yet", flush=True)
        realized = sfd.load_assets(schedule["execution_date"].min(), END, columns=["date", "barrid", "return"],
                                   in_universe=False).with_columns(pl.col("return") / 100)
        bench = sfd.load_benchmark(schedule["execution_date"].min(), END)
        returns, trades = simulate_interval_returns(orders, schedule, realized, bench, positions_dir=folder / "positions")
        returns = returns.select("date", "portfolio", "return").sort("date", "portfolio")
        returns.write_csv(folder / "daily_returns.csv"); returns.write_parquet(folder / "daily_returns.parquet")
        checks.write_csv(folder / "optimizer_checks.csv"); schedule.write_csv(folder / "execution_schedule.csv")
        summary(returns, 12).write_csv(folder / "performance_summary.csv")
        active = returns.filter(pl.col("portfolio") == "active")["return"]
        pl.DataFrame([{"target_annualized_te": TARGET_TE, "realized_annualized_te": float(active.std() * 12 ** .5),
                       "max_signal_date_ex_ante_te": checks["annualized_ex_ante_te"].max(),
                       "rebalance_count": schedule.height, "return_intervals": active.len()}]).write_csv(folder / "tracking_error_summary.csv")
        save_reports(folder, returns, checks, trades, f"FF3 model 4 monthly / {book}")
        (folder / "configuration.json").write_text(json.dumps({
            "signal": str(SIGNALS.resolve()), "start": str(START), "end": str(END), "frequency": "monthly", "book": book,
            "alpha": "0.05 * score * specific_risk/100", "target_te": TARGET_TE, "costs": "gross"}, indent=2) + "\n")
        print(summary(returns, 12), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--book", choices=BOOKS)
    ap.add_argument("--chunk", type=int)
    ap.add_argument("--chunk-size", type=int, default=12)
    ap.add_argument("--finalize", action="store_true")
    a = ap.parse_args()
    configure_data()
    finalize() if a.finalize else optimize_chunk(a.book, a.chunk, a.chunk_size)
