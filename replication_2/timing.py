"""Calendar boundaries for the 2024 expected-skewness specification.

All dates passed to these functions denote calendar months. Keeping the date
arithmetic here avoids confusing the 60-month skewness forecast with the
one-month return test.
"""

from dataclasses import dataclass
from datetime import date, timedelta


def month_start(value: date) -> date:
    return value.replace(day=1)


def add_months(value: date, n: int) -> date:
    value = month_start(value)
    index = value.year * 12 + value.month - 1 + n
    year, month_zero_based = divmod(index, 12)
    return date(year, month_zero_based + 1, 1)


def month_end(value: date) -> date:
    return add_months(value, 1) - timedelta(days=1)


@dataclass(frozen=True)
class MonthTiming:
    signal_month: date
    historical_first_day: date
    historical_last_day: date
    fit_outcome_month: date
    fit_predictor_month: date
    forecast_first_day: date
    forecast_last_day: date
    return_month: date


def methodology_2024_timing(signal_month: date, horizon_months: int = 60) -> MonthTiming:
    """At t, fit is_t on X_(t-T), then forecast is_(t+T) from X_t.

    The top-level SAS code indexes this fit by its predictor month t-T and
    joins those coefficients to the signal month t. Its date labels differ
    from the 2024 document, while the observable training pair is the same.
    """
    if horizon_months <= 0:
        raise ValueError("horizon_months must be positive")
    t = month_start(signal_month)
    return MonthTiming(
        signal_month=t,
        historical_first_day=add_months(t, 1 - horizon_months),
        historical_last_day=month_end(t),
        fit_outcome_month=t,
        fit_predictor_month=add_months(t, -horizon_months),
        forecast_first_day=add_months(t, 1),
        forecast_last_day=month_end(add_months(t, horizon_months)),
        return_month=add_months(t, 1),
    )
