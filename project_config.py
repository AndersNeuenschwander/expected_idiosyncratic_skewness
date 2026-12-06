"""Project-local configuration and the currently authorized research period."""

import datetime as dt
import os
from pathlib import Path

import dotenv
import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parent
dotenv.load_dotenv(PROJECT_ROOT / ".env", override=False)

TRAIN_START = dt.date(2000, 1, 1)
TRAIN_END = dt.date(2019, 12, 31)
# Keep these outputs separate from earlier unrestricted research caches.
RESULTS_DIR = "results/train_2000_2019"


def configure_data() -> None:
    """Configure sf-quant explicitly; its implicit dotenv search varies by caller."""
    import sf_quant.data as sfd

    missing = [key for key in ("ROOT", "DATABASE") if not os.environ.get(key)]
    if missing:
        raise RuntimeError(f"Set {', '.join(missing)} in {PROJECT_ROOT / '.env'}")
    sfd.env(root=os.environ["ROOT"], database=os.environ["DATABASE"])


def training_range(first: dt.date, last: dt.date) -> tuple[dt.date, dt.date]:
    """Clip auxiliary look-ahead requests to training; reject disjoint requests."""
    first, last = max(first, TRAIN_START), min(last, TRAIN_END)
    if first > last:
        raise ValueError("Requested dates do not overlap the 2000–2019 training period")
    return first, last


def read_training_parquet(path: str | Path) -> pl.DataFrame:
    """Filter dated caches before collection; exclude out-of-period forward targets.

    Use the dedicated training directory: filtering cannot undo a model previously
    fitted using future observations in an unrestricted cache.
    """
    frame = pl.scan_parquet(path)
    columns = frame.collect_schema().names()
    dates = [c for c in ("date", "month", "month_end") if c in columns]
    if not dates:
        raise ValueError(f"No research date column in {path}")
    frame = frame.filter(*[pl.col(c).is_between(TRAIN_START, TRAIN_END) for c in dates])
    if "ret_next" in columns and "month" in columns:
        frame = frame.with_columns(
            pl.when(pl.col("month").dt.offset_by("1mo") <= TRAIN_END)
            .then(pl.col("ret_next")).otherwise(None).alias("ret_next")
        )
    return frame.collect()
