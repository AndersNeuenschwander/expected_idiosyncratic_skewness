"""Fama-MacBeth tests of expected FF3 idiosyncratic skewness vs next-month returns.

This is the available-data analogue of BM&V Table 7, not its full specification:
historical SIC, book-to-market and several factor-loading controls are unavailable.
No portfolio sorts or backtests are performed here.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import sys

import numpy as np
import polars as pl
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import skew_lib as L
from build_initial_regressions import (OUT, MOMENT_DIR, build_features,
    common_sector_factors, configure_data)

START, END = dt.date(1987, 12, 1), dt.date(2005, 11, 1)
NW_LAGS = 4


def attach_one_month_iv(p: pl.DataFrame) -> pl.DataFrame:
    frames = []
    for path in sorted(MOMENT_DIR.glob("sums_*.parquet")):
        sums = pl.read_parquet(path).sort("permno", "month")
        iv, _ = L.ff3_resid_moments(sums.select(L._MONO_COLS).to_numpy(), 15)
        frames.append(sums.select("permno", "month").with_columns(pl.Series("iv_1m", iv).fill_nan(None)))
    iv1 = pl.concat(frames)
    return p.join(iv1, on=["permno", "month"], how="left")


def predict_skew(p: pl.DataFrame) -> pl.DataFrame:
    coefs = pl.read_csv(OUT / "monthly_coefficients_barra_common_sectors.csv", try_parse_dates=True)
    features = ["is", "iv", "mom", "turnover", "nasdaq", "small", "med"]
    sectors, _, _ = common_sector_factors()
    industry_cols = [f"industry_{i}" for i in range(len(sectors))]
    model_features = [*features, *industry_cols]
    # The 2024 Boyer methodology indexes beta by outcome month t: estimate
    # is_t ~ X_(t-60), then apply beta_t to X_t to forecast is_(t+60).
    # Do not shift coefficient dates an additional 60 months.
    coef = (coefs.pivot(on="term", index="month", values="coefficient")
            .rename({**{f"{c}_lag": f"b_{c}" for c in model_features}}))
    industry_betas = [f"b_{c}" for c in industry_cols]
    if industry_betas:
        coef = coef.with_columns(*[pl.col(c).fill_null(0.0) for c in industry_betas])
    panel = p.join(coef, on="month", how="inner")
    e = pl.lit(0.0)
    for c in model_features:
        e = e + pl.col(f"b_{c}") * pl.col(c)
    signal = (panel.filter((pl.col("turnover") > 0) & pl.col("mom").is_finite()
                           & pl.col("industry").is_not_null()
                           & pl.col("is").is_finite() & pl.col("iv").is_finite())
        .with_columns(e.alias("expected_is_T60"))
        .select("permno", "month", "expected_is_T60", "iv_1m", "size", "ret", "mom", "turnover"))
    next_ret = p.select("permno", pl.col("month").dt.offset_by("-1mo").alias("month"),
                        pl.col("ret").alias("ret_next"))
    return signal.join(next_ret, on=["permno", "month"], how="left")


def run() -> tuple[pl.DataFrame, pl.DataFrame]:
    p = attach_one_month_iv(build_features())
    data = predict_skew(p).filter(pl.col("month").is_between(START, END))
    data = data.with_columns(pl.col("size").log().alias("log_size"),
                             (pl.col("ret_next") * 100).alias("ret_next_pct"))
    data.write_parquet(OUT / "expected_skew_next_month_returns.parquet")
    model_specs = {
        "eis_only": ["expected_is_T60"],
        "eis_iv1m": ["expected_is_T60", "iv_1m"],
        "eis_iv1m_size": ["expected_is_T60", "iv_1m", "log_size"],
        "available_controls": ["expected_is_T60", "iv_1m", "log_size", "ret", "mom", "turnover"],
    }
    monthly = []
    for model, predictors in model_specs.items():
        for (month,), frame in sorted(data.partition_by("month", as_dict=True).items()):
            required = ["ret_next_pct", *predictors]
            obs = frame.drop_nulls(required).filter(
                pl.all_horizontal([pl.col(c).is_finite() for c in required]))
            if obs.height < len(predictors) + 50:
                continue
            X = sm.add_constant(obs.select(predictors).to_numpy(), has_constant="add")
            y = obs["ret_next_pct"].to_numpy()
            if np.linalg.matrix_rank(X) < X.shape[1]:
                continue
            fit = sm.OLS(y, X).fit()
            monthly.extend({"month": month, "model": model, "term": term,
                "coefficient": float(b), "t_stat_cs": float(t), "p_value_cs": float(pv),
                "n": obs.height, "adj_r2": float(fit.rsquared_adj)}
                for term, b, t, pv in zip(["intercept", *predictors], fit.params, fit.tvalues, fit.pvalues))
    coeffs = pl.DataFrame(monthly)
    coeffs.write_csv(OUT / "monthly_return_coefficients.csv")
    summary = []
    for (model, term), group in coeffs.partition_by("model", "term", as_dict=True).items():
        group = group.sort("month")
        x = group["coefficient"].to_numpy()
        if len(x) < 2:
            continue
        fit = sm.OLS(x, np.ones((len(x), 1))).fit(
            cov_type="HAC", cov_kwds={"maxlags": min(NW_LAGS, len(x) - 1), "use_correction": True})
        summary.append({"model": model, "term": term, "months": len(x),
            "mean_coefficient": float(x.mean()), "nw_t_stat": float(fit.tvalues[0]),
            "mean_n": float(group["n"].mean()), "mean_adj_r2": float(group["adj_r2"].mean())})
    result = pl.DataFrame(summary)
    result.write_csv(OUT / "return_regression_summary.csv")
    spec = {"formation_months": f"{START} through {END}", "dependent_variable": "CRSP return in month t+1, percentage points",
        "signal": "E_t[is_(t+60)]; apply coefficients indexed by outcome month t per Boyer methodology-2024",
        "estimation": "monthly Fama-MacBeth cross-sections; Newey-West HAC on coefficient means",
        "hac_lags": NW_LAGS, "universe": "share codes 10/11, exchange codes 1/2/3",
        "omitted_unavailable_controls": ["book-to-market", "Carhart UMD beta",
            "Pastor-Stambaugh liquidity beta", "coskewness beta"],
        "momentum_note": "11 monthly returns t-11..t-1; turnover is summed daily volume/shares outstanding",
        "industry_controls": "month-end Barra sector exposure category; proxy, not identical, to Ken French FF17",
        "portfolio_tests": "not run"}
    (OUT / "return_regression_specification.json").write_text(json.dumps(spec, indent=2) + "\n")
    return coeffs, result


def main() -> None:
    configure_data()
    coeffs, summary = run()
    print(f"monthly coefficients: {coeffs.height:,} rows")
    print(summary)


if __name__ == "__main__":
    main()
