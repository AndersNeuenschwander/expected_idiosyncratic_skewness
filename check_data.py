"""Inspect training-period coverage and a small sample through sf-quant.

    .venv/bin/python check_data.py

Only filenames within 2000–2019 are included in coverage. No holdout
observations are requested. sf-quant may inspect shared Parquet metadata.
"""

import datetime as dt
import os
from pathlib import Path

import polars as pl
import sf_quant.data as sfd

from project_config import TRAIN_START, TRAIN_END, configure_data


def main() -> None:
    configure_data()
    base = Path(os.environ["ROOT"]) / "groups/grp_quant/database" / os.environ["DATABASE"]
    print(f"Training period: {TRAIN_START} through {TRAIN_END}")
    coverage = {}
    for table in ("assets", "exposures", "covariances", "factors"):
        ys = [year for year in range(TRAIN_START.year, TRAIN_END.year + 1)
              if (base / table / f"{table}_{year}.parquet").is_file()]
        coverage[table] = ys
        missing = sorted(set(range(TRAIN_START.year, TRAIN_END.year + 1)) - set(ys))
        print(f"{table:12s}: {len(ys)}/20 training-year files; missing: {missing or 'none'}")
    if not coverage["assets"]:
        raise RuntimeError("No training asset files found; check ROOT and DATABASE in .env")

    # Fama-French is a shared file in this database, not annual partitions.
    ff = sfd.load_fama_french(TRAIN_START, TRAIN_END)
    ff_years = set(ff["date"].dt.year().unique().to_list())
    missing_ff = sorted(set(range(TRAIN_START.year, TRAIN_END.year + 1)) - ff_years)
    print(f"ff5_factors : training years missing: {missing_ff or 'none'}; {ff.height:,} daily rows")

    first = coverage["assets"][0]
    # Native loader, restricted to the first calendar week of training coverage.
    sample = sfd.load_assets(
        start=dt.date(first, 1, 1), end=dt.date(first, 1, 7),
        columns=["date", "barrid", "return", "specific_return", "specific_risk",
                 "market_cap", "predicted_beta", "price", "in_universe"],
        in_universe=True,
    )
    print("\nTraining sample:", sample.shape)
    print(sample.group_by("date").agg(
        pl.len().alias("in_universe_rows"),
        pl.col("specific_return").is_not_null().mean().alias("share_spec_ret"),
    ).sort("date"))
    for T in (60, 24):
        print(f"T={T}: full-window signal warm-up is about {2*T//12} years from {first}")


if __name__ == "__main__":
    main()
