"""Step 0: how far back does the Silver Fund data go, and do the columns we need exist?

Run on Fulton from ~/Projects/expected_idiosyncratic_skewness (login node is fine, it only reads schemas):
    ../optimizer/.venv/bin/python check_data.py
"""

import os
import re
from pathlib import Path

import dotenv
import polars as pl

dotenv.load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)
base = Path(os.environ["ROOT"]) / "groups/grp_quant/database" / os.environ["DATABASE"]


def years(table: str) -> list[int]:
    found = sorted(int(m.group(1)) for f in (base / table).glob("*.parquet")
                   if (m := re.search(r"(\d{4})\.parquet$", f.name)))
    return found


for table in ["assets", "exposures", "covariances", "ff5_factors", "factors"]:
    ys = years(table)
    print(f"{table:12s} {ys[0] if ys else None} - {ys[-1] if ys else None}  ({len(ys)} files)")

first = years("assets")[0]
schema = pl.scan_parquet(base / "assets" / f"assets_{first}.parquet").collect_schema()
need = ["date", "barrid", "return", "specific_return", "specific_risk", "market_cap",
        "predicted_beta", "price", "in_universe"]
print("\nassets columns missing:", [c for c in need if c not in schema] or "none")

# first date with a real in-universe cross-section and non-null specific returns
sample = (
    pl.scan_parquet(base / "assets" / f"assets_{first}.parquet")
    .filter(pl.col("in_universe"))
    .group_by(pl.col("date").dt.month().alias("month"))
    .agg(pl.len().alias("rows"), pl.col("specific_return").is_not_null().mean().alias("share_spec_ret"))
    .sort("month")
    .collect()
)
print(f"\nin-universe rows by month in {first}:\n{sample}")

for T in (60, 24):
    print(f"T={T}: first expected-skew signal at about {first + 2 * T // 12}")
