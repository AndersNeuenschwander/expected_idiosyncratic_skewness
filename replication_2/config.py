"""Explicit defaults for the independent replication_2 implementation."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Specification:
    first_input_date: date = date(1963, 7, 1)
    last_input_date: date = date(2019, 12, 31)
    forecast_months: int = 60
    minimum_daily_returns: int = 250
    share_codes: tuple[int, ...] = (10, 11)
    exchange_codes: tuple[int, ...] = (1, 2, 3)
    residual_model: str = "ff3"
    industry_proxy: str = "barra_common_sectors"
    coefficient_timing: str = "methodology_2024"
    return_horizon_months: int = 1


DEFAULT = Specification()
