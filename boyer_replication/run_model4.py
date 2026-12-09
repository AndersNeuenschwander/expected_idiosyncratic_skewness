"""Paper model 4 (no industry dummies) on CRSP FF3 residual skewness, 1995-2019.

Reuses the feature panel that build_initial_regressions.py caches (FF3 residual is/iv from sf-quant CRSP daily
returns and the sf-quant Fama-French table, 250-day minimum, 11-month momentum, summed turnover, NASDAQ, size
terciles over all CRSP common stocks). Dropping the Barra industry dummies removes the only Barra input, so the
signal exists for every month 1995-2019 instead of starting mid-2000.

Writes boyer_replication/results/model4/:
  monthly_coefficients_model4.csv, summary_model4.csv            (Table 2 analogue, 1988-2005 and 1995-2019)
  expected_skew_next_month_returns.parquet, return_regression_summary.csv, monthly_return_coefficients.csv (Table 7)
  quintile_backtest_summary.csv, monthly_quintile_returns.csv, daily_quintile_returns.csv            (Table 3)
  crsp_barra_link.parquet, and the fund-backtest signal cache signal_cache/signals_{year}.parquet
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import sys

import numpy as np
import polars as pl
import statsmodels.api as sm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import build_initial_regressions as B
import run_expected_return_regressions as R
import run_quintile_backtest as Q
from project_config import configure_data

OUT = B.OUT / "model4"
CACHE = OUT / "signal_cache"
FEATURES = ["is", "iv", "mom", "turnover", "nasdaq", "small", "med"]
START, END = dt.date(1995, 1, 1), dt.date(2019, 11, 1)   # formation months; returns run through 2019-12
PAPER_WINDOW = (dt.date(1988, 1, 1), dt.date(2005, 12, 1))


def regressions(p: pl.DataFrame) -> pl.DataFrame:
    """Each outcome month t: OLS of is_t on [1, X_(t-60)]; coefficients indexed by t (Boyer 2024)."""
    lag = p.select("permno", pl.col("month").dt.offset_by("60mo"), *[pl.col(c).alias(f"{c}_lag") for c in FEATURES])
    panel = (p.select("permno", "month", "is").join(lag, on=["permno", "month"], how="inner")
             .filter(pl.col("month").is_between(dt.date(1973, 1, 1), dt.date(2019, 12, 1))))
    cols = [f"{c}_lag" for c in FEATURES]
    rows = []
    for (month,), g in sorted(panel.partition_by("month", as_dict=True).items()):
        obs = g.drop_nulls(["is", *cols]).filter(
            (pl.col("turnover_lag") > 0) & pl.all_horizontal([pl.col(c).is_finite() for c in ["is", *cols]]))
        if obs.height <= len(cols) + 2:
            continue
        X = sm.add_constant(obs.select(cols).to_numpy(), has_constant="add")
        if np.linalg.matrix_rank(X) < X.shape[1]:
            continue
        fit = sm.OLS(obs["is"].to_numpy(), X).fit()
        rows.extend({"month": month, "term": term, "coefficient": float(b), "t_stat_ols": float(t),
                     "p_value_ols": float(pv), "n": obs.height, "adj_r2": float(fit.rsquared_adj)}
                    for term, b, t, pv in zip(["intercept", *cols], fit.params, fit.tvalues, fit.pvalues))
    coefs = pl.DataFrame(rows)
    coefs.write_csv(OUT / "monthly_coefficients_model4.csv")
    summaries = []
    for label, (a, b) in {"1988-2005": PAPER_WINDOW, "1995-2019": (START, dt.date(2019, 12, 1))}.items():
        c = coefs.filter(pl.col("month").is_between(a, b))
        avg = c.group_by("term").agg(pl.col("coefficient").mean().alias("mean_coefficient"),
                                     pl.col("month").n_unique().alias("months"), pl.col("n").mean().alias("mean_n"),
                                     pl.col("adj_r2").mean().alias("mean_adj_r2"))
        sig = (c.join(avg.select("term", "mean_coefficient"), on="term")
               .group_by("term").agg(((pl.col("coefficient") * pl.col("mean_coefficient") > 0)
                                      & (pl.col("p_value_ols") < .05)).mean().alias("paper_comparable_pctsig")))
        summaries.append(avg.join(sig, on="term").with_columns(pl.lit(label).alias("window")))
    pl.concat(summaries).write_csv(OUT / "summary_model4.csv")
    return coefs


def make_predict(coefs: pl.DataFrame):
    b = coefs.pivot(on="term", index="month", values="coefficient").rename(
        {"intercept": "b_const", **{f"{c}_lag": f"b_{c}" for c in FEATURES}})

    def predict(p: pl.DataFrame) -> pl.DataFrame:   # drop-in for R.predict_skew (same output columns)
        e = pl.col("b_const")
        for c in FEATURES:
            e = e + pl.col(f"b_{c}") * pl.col(c)
        signal = (p.join(b, on="month", how="inner")
                  .filter((pl.col("turnover") > 0) & pl.all_horizontal([pl.col(c).is_finite() for c in FEATURES]))
                  .with_columns(e.alias("expected_is_T60"))
                  .select("permno", "month", "expected_is_T60", "iv_1m", "size", "ret", "mom", "turnover"))
        nxt = p.select("permno", pl.col("month").dt.offset_by("-1mo").alias("month"), pl.col("ret").alias("ret_next"))
        return signal.join(nxt, on=["permno", "month"], how="left")
    return predict


def _has(load, col: str) -> bool:
    try:
        return load(col).width > 0
    except Exception:
        return False


def crsp_barra_link(first: int, last: int) -> pl.DataFrame:
    """month, permno, barrid: one-to-one matches on 8-character CUSIP (ticker if CUSIP is unavailable)."""
    import sf_quant.data as sfd
    d0, d1 = dt.date(last, 1, 1), dt.date(last, 1, 31)
    key = "cusip" if _has(lambda c: sfd.load_assets(d0, d1, ["date", "barrid", c]), "cusip") else "ticker"
    loaders = [(f, c) for f in (sfd.load_crsp_monthly, sfd.load_crsp_daily)
               for c in (["ncusip", "cusip"] if key == "cusip" else ["ticker"])]
    crsp_load, crsp_key = next(((f, c) for f, c in loaders
                                if _has(lambda c, f=f: f(d0, d1, ["date", "permno", c]), c)), (None, None))
    if crsp_load is None:
        raise ValueError(f"No CRSP column to match Barra {key}")
    norm = (lambda e: e.cast(pl.String).str.to_uppercase().str.strip_chars().str.slice(0, 8))
    parts = []
    for y in range(first, last + 1):
        s, e = dt.date(y, 1, 1), dt.date(y, 12, 31)
        a = (sfd.load_assets(s, e, ["date", "barrid", key]).drop_nulls(key)
             .group_by("barrid", pl.col("date").dt.truncate("1mo").alias("month")).agg(norm(pl.col(key)).last().alias("k")))
        c = (crsp_load(s, e, ["date", "permno", crsp_key]).drop_nulls(crsp_key)
             .group_by("permno", pl.col("date").dt.truncate("1mo").alias("month")).agg(norm(pl.col(crsp_key)).last().alias("k")))
        m = a.join(c, on=["k", "month"], how="inner")
        m = m.filter((pl.len().over("barrid", "month") == 1) & (pl.len().over("permno", "month") == 1))
        parts.append(m.select("month", "permno", "barrid"))
        print(f"link {y} ({key}->{crsp_key}): {m.height:,} matches, {m.height / max(a.height, 1):.0%} of Barra stock-months",
              flush=True)
    return pl.concat(parts)


def signal_cache(sig: pl.DataFrame, link: pl.DataFrame) -> pl.DataFrame:
    """Fund-backtest signal on each month's last Barra trading day: E_skew and score = -z(E) over linked
    in-universe names. Formation month m uses CRSP data through the end of m, so it is known at that close."""
    import sf_quant.data as sfd
    CACHE.mkdir(parents=True, exist_ok=True)
    cov = []
    for y in range(START.year, END.year + 1):
        u = sfd.load_assets(dt.date(y, 1, 1), dt.date(y, 12, 31), ["date", "barrid"], in_universe=True)
        last = u.group_by(pl.col("date").dt.truncate("1mo").alias("month")).agg(pl.col("date").max().alias("last"))
        u = (u.with_columns(pl.col("date").dt.truncate("1mo").alias("month")).join(last, on="month")
             .filter(pl.col("date") == pl.col("last")).select("date", "month", "barrid"))
        s = (u.join(link, on=["month", "barrid"], how="inner")
             .join(sig.select("permno", "month", pl.col("expected_is_T60").alias("E_skew")), on=["permno", "month"], how="inner")
             .filter(pl.col("E_skew").is_finite() & pl.col("month").is_between(START, END))
             .with_columns((-(pl.col("E_skew") - pl.col("E_skew").mean()) / pl.col("E_skew").std()).over("date").alias("score"),
                           pl.col("date").alias("forecast_asof"))
             .select("date", "barrid", "permno", "E_skew", "score", "forecast_asof"))
        s.write_parquet(CACHE / f"signals_{y}.parquet")
        cov.append(u.group_by("date").len("universe").join(s.group_by("date").len("scored"), on="date", how="left"))
        print(f"signal cache {y}: {s.height:,} rows", flush=True)
    coverage = pl.concat(cov).sort("date").with_columns((pl.col("scored") / pl.col("universe")).alias("share"))
    coverage.write_csv(CACHE / "coverage.csv")
    return coverage


def main() -> None:
    configure_data()
    OUT.mkdir(parents=True, exist_ok=True)
    p = B.build_features()                     # cached by build_initial_regressions.py (job andy_boyer)
    coefs = regressions(p)
    print(pl.read_csv(OUT / "summary_model4.csv"), flush=True)

    # Table 7 and Table 3 with Andy's code, pointed at the model-4 signal and the 1995-2019 window.
    R.OUT, R.START, R.END, R.predict_skew = OUT, START, END, make_predict(coefs)
    R.run()
    (OUT / "return_regression_specification.json").write_text(json.dumps({
        "signal": "paper model 4: is, iv, mom, turnover, nasdaq, small, med at t-60 plus intercept; no industries",
        "formation_months": f"{START} through {END}", "residuals": "FF3 (sf-quant CRSP daily + Fama-French table)",
        "estimation": "monthly Fama-MacBeth, Newey-West 4 lags"}, indent=2) + "\n")
    Q.OUT, Q.SIGNAL_FILE = OUT, OUT / "expected_skew_next_month_returns.parquet"
    Q.main()

    sig = pl.read_parquet(OUT / "expected_skew_next_month_returns.parquet")
    link = crsp_barra_link(START.year, END.year)
    link.write_parquet(OUT / "crsp_barra_link.parquet")
    coverage = signal_cache(sig, link)
    (CACHE / "signal_specification.json").write_text(json.dumps({
        "version": "ff3_crsp_model4_monthly_v1", "forecast": "E_t[is_(t+60)], paper model 4, FF3 residuals",
        "score": "-zscore(E_skew) per month-end over linked in-universe names", "link": "CRSP permno -> barrid by CUSIP",
        "months": f"{START} through {END}"}, indent=2) + "\n")
    print(f"mean share of universe scored: {coverage['share'].mean():.1%}")


if __name__ == "__main__":
    main()
