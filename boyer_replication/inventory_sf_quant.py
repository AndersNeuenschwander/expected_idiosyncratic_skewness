"""Inventory sf-quant coverage and fields for the Boyer replication.

Run from the project root with its configured environment. This is an input
audit only: it does not build signals or fit the paper's prediction models.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import sys

import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
from project_config import configure_data


FIRST_YEAR, LAST_YEAR = 1951, 2019
SAMPLE_START, SAMPLE_END = dt.date(1951, 1, 1), dt.date(2019, 12, 31)


def main() -> None:
    configure_data()
    import sf_quant.data as sfd

    base = Path(os.environ["ROOT"]) / "groups/grp_quant/database" / os.environ["DATABASE"]
    years = list(range(FIRST_YEAR, LAST_YEAR + 1))
    assets_dir = base / "assets"
    asset_files = {y: assets_dir / f"assets_{y}.parquet" for y in years}
    existing = [y for y, path in asset_files.items() if path.is_file()]
    report: dict[str, object] = {
        "period_requested": [SAMPLE_START.isoformat(), SAMPLE_END.isoformat()],
        "database_tables": sorted(p.name for p in base.iterdir() if p.is_dir()),
        "asset_partition_years": existing,
        "asset_partition_years_missing": sorted(set(years) - set(existing)),
        "asset_schema_by_year": {},
        "daily_factor_coverage": {},
        "sample": {},
    }
    # Schema reads are metadata-only and identify optional CRSP identifiers and
    # characteristics without assuming that every sf-quant database has them.
    sample_years = sorted({y for y in (existing[0] if existing else None, 2000, 2019) if y in existing})
    for year in sample_years:
        report["asset_schema_by_year"][str(year)] = pl.scan_parquet(asset_files[year]).collect_schema().names()

    # sf-quant's canonical asset interface is Barrid keyed. Keep all returned
    # columns in the audit so CRSP identifiers, if present, are discoverable.
    sample_years = sorted({y for y in (existing[0] if existing else None, 2000, 2019) if y in existing})
    for year in sample_years:
        start = dt.date(year, 1, 1)
        end = min(dt.date(year, 12, 31), SAMPLE_END)
        if start > end:
            continue
        try:
            frame = sfd.load_assets(start=start, end=end)
        except TypeError:
            # Some installed releases require explicit columns; request only
            # stable documented core fields, then use the parquet schema above.
            frame = sfd.load_assets(start=start, end=end, columns=["date", "barrid", "return"])
        if frame.is_empty():
            report["sample"][str(year)] = {"rows": 0, "columns": frame.columns}
            continue
        dates = frame["date"]
        report["sample"][str(year)] = {
            "rows": frame.height,
            "columns": frame.columns,
            "first_date": str(dates.min()),
            "last_date": str(dates.max()),
            "unique_securities": frame["barrid"].n_unique() if "barrid" in frame.columns else None,
        }
    try:
        ff = sfd.load_fama_french(SAMPLE_START, SAMPLE_END)
        report["daily_factor_coverage"] = {
            "rows": ff.height,
            "columns": ff.columns,
            "first_date": str(ff["date"].min()) if ff.height else None,
            "last_date": str(ff["date"].max()) if ff.height else None,
            "years_present": sorted(ff["date"].dt.year().unique().to_list()) if ff.height else [],
        }
    except Exception as exc:  # Preserve a useful audit even when factor data are unavailable.
        report["daily_factor_coverage"] = {"error": f"{type(exc).__name__}: {exc}"}

    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
