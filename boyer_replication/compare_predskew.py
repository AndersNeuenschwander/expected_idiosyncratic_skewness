"""Compare locally generated EIS signals with Boyer's posted predskew file."""
from __future__ import annotations

import os
from pathlib import Path

import polars as pl

OUT = Path(os.environ.get("BOYER_REPL_OUT", Path(__file__).resolve().parent / "results"))
REFERENCE = Path(__file__).resolve().parent / "predskew.txt"


def compare() -> pl.DataFrame:
    local = pl.read_parquet(OUT / "expected_skew_next_month_returns.parquet").select(
        "month", "permno", pl.col("expected_is_T60").alias("local_expected_is"))
    posted = (pl.read_csv(REFERENCE, separator=" ", has_header=False,
                          new_columns=["yyyymm", "permno", "posted_expected_is", "posted_expected_total"],
                          infer_schema_length=1000)
        .with_columns(
            pl.col("yyyymm").cast(pl.String),
            pl.col("permno").cast(pl.Int64),
            pl.col("posted_expected_is").cast(pl.Float64),
            pl.col("posted_expected_total").cast(pl.Float64))
        .with_columns(pl.date(pl.col("yyyymm").str.slice(0, 4).cast(pl.Int32),
                              pl.col("yyyymm").str.slice(4, 2).cast(pl.Int32), pl.lit(1)).alias("month"))
        .select("month", "permno", "posted_expected_is", "posted_expected_total"))
    joined = local.join(posted, on=["month", "permno"], how="inner").filter(
        pl.col("local_expected_is").is_finite() & pl.col("posted_expected_is").is_finite())
    if joined.is_empty():
        raise ValueError("No overlapping month/permno forecasts; check identifier mapping and date coverage")
    summary = joined.select(
        pl.len().alias("n_matched"),
        pl.col("month").min().alias("first_month"),
        pl.col("month").max().alias("last_month"),
        pl.corr("local_expected_is", "posted_expected_is").alias("correlation"),
        (pl.col("local_expected_is") - pl.col("posted_expected_is")).mean().alias("mean_difference"),
        ((pl.col("local_expected_is") - pl.col("posted_expected_is")) ** 2).mean().sqrt().alias("rmse"),
        pl.col("local_expected_is").mean().alias("local_mean"),
        pl.col("posted_expected_is").mean().alias("posted_mean"),
    )
    summary.write_csv(OUT / "predskew_comparison_summary.csv")
    joined.write_parquet(OUT / "predskew_comparison_matches.parquet")
    return summary


if __name__ == "__main__":
    print(compare())
