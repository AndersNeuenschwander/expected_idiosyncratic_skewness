"""Monthly and daily CRSP quintile returns for expected-FF3-skew signals.

Portfolios form each signal month, sort low-to-high expected skewness, and
realize returns over the next month. Industry controls are not used.
"""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
import sys

import numpy as np
import polars as pl
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from project_config import configure_data

OUT = Path(os.environ.get("BOYER_REPL_OUT", Path(__file__).resolve().parent / "results"))
SIGNAL_FILE = OUT / "expected_skew_next_month_returns.parquet"


def form_quintiles() -> pl.DataFrame:
    sig = pl.read_parquet(SIGNAL_FILE).filter(
        pl.col("expected_is_T60").is_finite() & pl.col("size").is_finite() & (pl.col("size") > 0))
    sig = sig.with_columns(pl.col("expected_is_T60").rank("ordinal").over("month").alias("_rank"),
                           pl.len().over("month").alias("_n"))
    return (sig.with_columns((((pl.col("_rank") - 1) * 5) // pl.col("_n") + 1).cast(pl.Int8).alias("quintile"),
                             pl.col("month").dt.offset_by("1mo").alias("return_month"))
            .drop("_rank", "_n"))


def monthly_backtest(formed: pl.DataFrame) -> pl.DataFrame:
    import sf_quant.data as sfd

    returns = []
    years = sorted(formed["return_month"].dt.year().unique().to_list())
    for year in years:
        raw = sfd.load_crsp_monthly(dt.date(year, 1, 1), dt.date(year, 12, 31),
                                    ["date", "permno", "ret"])
        returns.append(raw.with_columns(pl.col("date").dt.truncate("1mo").alias("return_month"))
                       .select("permno", "return_month", pl.col("ret").alias("ret_month")))
        print(f"loaded monthly returns {year}", flush=True)
    raw_ret = pl.concat(returns)
    joined = formed.join(raw_ret, on=["permno", "return_month"], how="left")
    result = (joined.group_by("return_month", "quintile").agg(
        pl.len().alias("n_formed"), pl.col("ret_month").count().alias("n_returned"),
        pl.col("ret_month").mean().alias("ew_return"),
        (pl.col("ret_month") * pl.col("size")).sum().alias("vw_numerator"),
        pl.col("size").filter(pl.col("ret_month").is_not_null()).sum().alias("vw_denominator"),
        pl.col("size").sum().alias("formed_cap"))
        .with_columns((pl.col("vw_numerator") / pl.col("vw_denominator")).alias("vw_return"),
                      (pl.col("n_returned") / pl.col("n_formed")).alias("count_coverage"),
                      (pl.col("vw_denominator") / pl.col("formed_cap")).alias("cap_coverage"))
        .sort("return_month", "quintile"))
    result.write_csv(OUT / "monthly_quintile_returns.csv")
    return result


def daily_backtest(formed: pl.DataFrame) -> pl.DataFrame:
    import sf_quant.data as sfd

    parts = []
    years = sorted(formed["return_month"].dt.year().unique().to_list())
    for year in years:
        raw = sfd.load_crsp_daily(dt.date(year, 1, 1), dt.date(year, 12, 31),
                                  ["date", "permno", "ret"])
        raw = (raw.filter(pl.col("ret").is_not_null() & (pl.col("ret") >= -1))
            .with_columns(pl.col("date").dt.truncate("1mo").alias("return_month"))
            .select("date", "permno", "return_month", pl.col("ret").alias("ret_daily")))
        months = formed.filter(pl.col("return_month").dt.year() == year)
        joined = (months.join(raw, on=["permno", "return_month"], how="inner")
            .sort("return_month", "quintile", "permno", "date")
            .with_columns((1 + pl.col("ret_daily")).cum_prod()
                .over("return_month", "quintile", "permno").alias("_cum_gross"))
            .with_columns(pl.col("_cum_gross").shift(1)
                .over("return_month", "quintile", "permno").fill_null(1.0).alias("_drift"),
                (pl.col("size") * pl.col("_cum_gross").shift(1)
                 .over("return_month", "quintile", "permno").fill_null(1.0)).alias("_daily_cap")))
        daily = (joined.group_by("date", "return_month", "quintile").agg(
            pl.len().alias("n_observed"),
            (pl.col("ret_daily") * pl.col("_drift")).sum().alias("ew_num"),
            pl.col("_drift").sum().alias("ew_den"),
            (pl.col("ret_daily") * pl.col("_daily_cap")).sum().alias("vw_num"),
            pl.col("_daily_cap").sum().alias("vw_den"),
            pl.col("size").sum().alias("observed_cap"))
            .with_columns((pl.col("ew_num") / pl.col("ew_den")).alias("ew_return"),
                          (pl.col("vw_num") / pl.col("vw_den")).alias("vw_return")))
        # Attach formed counts/market cap so daily return coverage is auditable.
        formed_stats = months.group_by("return_month", "quintile").agg(
            pl.len().alias("n_formed"), pl.col("size").sum().alias("formed_cap"))
        parts.append(daily.join(formed_stats, on=["return_month", "quintile"], how="left")
            .with_columns((pl.col("n_observed") / pl.col("n_formed")).alias("count_coverage"),
                          (pl.col("observed_cap") / pl.col("formed_cap")).alias("cap_coverage")))
        print(f"loaded daily quintile returns {year}", flush=True)
    result = pl.concat(parts).sort("date", "quintile")
    result.write_csv(OUT / "daily_quintile_returns.csv")
    return result


def summarize(frame: pl.DataFrame, date_col: str, value_col: str, lags: int, frequency: str) -> list[dict]:
    rows = []
    for (q,), group in frame.partition_by("quintile", as_dict=True).items():
        x = group.sort(date_col)[value_col].drop_nulls().to_numpy()
        if len(x) < 2:
            continue
        hac = sm.OLS(x, np.ones((len(x), 1))).fit(
            cov_type="HAC", cov_kwds={"maxlags": min(lags, len(x)-1), "use_correction": True})
        rows.append({"frequency": frequency, "portfolio": f"Q{q}", "n_periods": len(x),
            "mean_return": float(x.mean()), "annualized_mean_return": float(x.mean() * (12 if frequency == "monthly" else 252)),
            "nw_t_stat_mean": float(hac.tvalues[0]),
            "mean_count_coverage": float(group["count_coverage"].mean()),
            "mean_cap_coverage": float(group["cap_coverage"].mean())})
    piv = frame.group_by(date_col).agg(
        pl.col(value_col).filter(pl.col("quintile") == 1).first().alias("q1"),
        pl.col(value_col).filter(pl.col("quintile") == 5).first().alias("q5"))
    if piv.height:
        x = (piv["q1"] - piv["q5"]).drop_nulls().to_numpy()
        if len(x) > 1:
            hac = sm.OLS(x, np.ones((len(x), 1))).fit(
                cov_type="HAC", cov_kwds={"maxlags": min(lags, len(x)-1), "use_correction": True})
            rows.append({"frequency": frequency, "portfolio": "Q1-Q5", "n_periods": len(x),
                "mean_return": float(x.mean()), "annualized_mean_return": float(x.mean() * (12 if frequency == "monthly" else 252)),
                "nw_t_stat_mean": float(hac.tvalues[0]), "mean_count_coverage": None, "mean_cap_coverage": None})
    return rows


def main() -> None:
    configure_data()
    formed = form_quintiles()
    monthly = monthly_backtest(formed)
    daily = daily_backtest(formed)
    rows = []
    for weighting, col, lag in [("equal_weight", "ew_return", 4), ("value_weight", "vw_return", 4)]:
        rows += [{"weighting": weighting, **r} for r in summarize(monthly, "return_month", col, lag, "monthly")]
        rows += [{"weighting": weighting, **r} for r in summarize(daily, "date", col, 5, "daily")]
    pl.DataFrame(rows).write_csv(OUT / "quintile_backtest_summary.csv")
    print(pl.DataFrame(rows))


if __name__ == "__main__":
    main()
