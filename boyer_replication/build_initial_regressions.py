"""Build FF3 residual moments and the paper's initial skewness regressions.

Uses sf-quant CRSP and daily FF3 data, with common shares (share codes 10/11)
on NYSE/AMEX/NASDAQ (exchange codes 1/2/3). Barra sector exposures provide
industry controls; they are a proxy for the paper's French FF17 categories.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import sys

import numpy as np
import polars as pl
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import skew_lib as L
from project_config import configure_data

OUT = Path(os.environ.get("BOYER_REPL_OUT", Path(__file__).resolve().parent / "results"))
START_YEAR, END_YEAR = 1963, 2019
MIN_DAYS = 250  # SAS reproduction brief: PROC MEANS window eligibility screen.
MONTHLY_DIR = OUT / "monthly_inputs"
MOMENT_DIR = OUT / "ff3_moments"
TOTAL_MOMENT_COLS = ["total_n", "total_s1", "total_s2", "total_s3"]


def yr_bounds(year: int) -> tuple[dt.date, dt.date]:
    return dt.date(year, 1, 1), dt.date(year, 12, 31)


def load_events(end: dt.date) -> pl.DataFrame:
    """Read CRSP event snapshots, which sf-quant stores but does not expose via a loader."""
    base = Path(os.environ["ROOT"]) / "groups/grp_quant/database" / os.environ["DATABASE"]
    paths = [base / "crsp_events" / f"crsp_events_{year}.parquet"
             for year in range(1925, end.year + 1)]
    paths = [path for path in paths if path.exists()]
    if not paths:
        return pl.DataFrame(schema={"date": pl.Date, "permno": pl.Int64,
                                   "shrcd": pl.Int64, "exchcd": pl.Int64,
                                   "ticker": pl.String})
    return (pl.scan_parquet(paths).filter(pl.col("date") <= end)
            .select("date", "permno", "shrcd", "exchcd", "ticker").collect())


def asof_codes(observations: pl.DataFrame, events: pl.DataFrame) -> pl.DataFrame:
    """Attach the latest CRSP share/exchange-code update on or before each date."""
    right = events.rename({"date": "event_date"}).sort("event_date", "permno")
    left = observations.sort("date", "permno")
    return left.join_asof(right, left_on="date", right_on="event_date", by="permno",
                          strategy="backward", check_sortedness=False)


def common_sector_factors() -> tuple[list[str], int, int]:
    """Sector factors present in every sf-quant exposure year before 2020."""
    import sf_quant.data as sfd

    sectors = set(sfd.get_factor_names("sector"))
    base = Path(os.environ["ROOT"]) / "groups/grp_quant/database" / os.environ["DATABASE"] / "exposures"
    annual = []
    for path in sorted(base.glob("exposures_*.parquet")):
        try:
            year = int(path.stem.rsplit("_", 1)[1])
        except ValueError:
            continue
        if year < 2020:
            annual.append((year, set(pl.scan_parquet(path).collect_schema().names())))
    if not annual:
        raise FileNotFoundError(f"No pre-2020 sf-quant exposures found under {base}")
    common = sectors.intersection(*(columns for _, columns in annual))
    if not common:
        raise ValueError("No Barra sector factors are present in every pre-2020 exposure partition")
    return sorted(common), min(y for y, _ in annual), max(y for y, _ in annual)


def barra_industry_panel(months: list[dt.date]) -> tuple[pl.DataFrame, list[str]]:
    """Return month/ticker/industry mapped from sf-quant Barra sector exposures.

    The CRSP panel is keyed by PERMNO while sf-quant's Barra data is keyed by
    BARRID. Join the dated security ticker snapshots conservatively: ambiguous
    ticker mappings are discarded rather than assigning a potentially wrong
    industry's code. Only the largest positive sector exposure defines the
    categorical industry, matching the existing project pipeline.
    """
    import sf_quant.data as sfd

    sectors, _, _ = common_sector_factors()
    if not months:
        return pl.DataFrame(schema={"month": pl.Date, "ticker": pl.String,
                                   "industry": pl.Int32}), sectors
    first = min(months)
    last_month = max(months)
    last = (last_month.replace(day=1) + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
    assets = sfd.load_assets(start=first, end=last, columns=["date", "barrid", "ticker"], in_universe=True)
    exposure = sfd.load_exposures(start=first, end=last, in_universe=True,
                                  columns=["date", "barrid", *sectors])
    sector_exprs = [pl.col(c).fill_null(0.0) for c in sectors]
    industry = (exposure
        .select("date", "barrid",
                pl.when(pl.max_horizontal(sector_exprs) > 0)
                  .then(pl.concat_list(sector_exprs).list.arg_max())
                  .otherwise(None).cast(pl.Int32).alias("industry")))
    monthly_assets = (assets
        .with_columns(pl.col("date").dt.truncate("1mo").alias("month"))
        .filter(pl.col("month").is_in(months))
        .join(industry, on=["date", "barrid"], how="inner")
        .sort("date").group_by("month", "barrid").last())
    mapping = (monthly_assets
        .select("month", "barrid", pl.col("ticker").str.strip_chars().str.to_uppercase().alias("ticker"), "industry")
        .drop_nulls("ticker")
        .group_by("month", "ticker").agg(
            pl.col("barrid").n_unique().alias("_n_barrid"),
            pl.col("industry").first())
        .filter(pl.col("_n_barrid") == 1).drop("_n_barrid"))
    return mapping, sectors


def build_monthly_inputs() -> None:
    import sf_quant.data as sfd

    MONTHLY_DIR.mkdir(parents=True, exist_ok=True)
    MOMENT_DIR.mkdir(parents=True, exist_ok=True)
    events_all = load_events(dt.date(END_YEAR, 12, 31))
    _, first_exposure_year, _ = common_sector_factors()
    for year in range(START_YEAR, END_YEAR + 1):
        out = MONTHLY_DIR / f"inputs_{year}.parquet"
        sums_out = MOMENT_DIR / f"sums_{year}.parquet"
        if out.exists() and sums_out.exists():
            try:
                old = pl.read_parquet(out)
                if "industry" in old.columns:
                    continue
                if year < first_exposure_year:
                    old = old.with_columns(
                        pl.lit(None, dtype=pl.String).alias("ticker"),
                        pl.lit(None, dtype=pl.Int32).alias("industry"))
                    old.write_parquet(out)
                    continue
                events = events_all.filter(pl.col("date") <= dt.date(year, 12, 31))
                dated = asof_codes(old.select("date", "permno"), events).select("date", "permno", "ticker")
                old = old.join(dated, on=["date", "permno"], how="left")
                old = old.with_columns(pl.col("ticker").str.strip_chars().str.to_uppercase())
                months = old["month"].unique().sort().to_list()
                industry_map, _ = barra_industry_panel(months)
                unique_tickers = (old.group_by("month", "ticker")
                    .agg(pl.col("permno").n_unique().alias("_n_permno"))
                    .filter(pl.col("_n_permno") == 1).select("month", "ticker"))
                old = old.join(unique_tickers, on=["month", "ticker"], how="inner")
                old = old.join(industry_map, on=["month", "ticker"], how="left")
                old.write_parquet(out)
                print(f"attached Barra sectors {year}: {old.height:,} monthly rows", flush=True)
                continue
            except Exception:
                pass
        start, end = yr_bounds(year)
        daily = sfd.load_crsp_daily(start, end, ["date", "permno", "ret", "vol", "shrout"])
        events = events_all.filter(pl.col("date") <= end)
        factors = sfd.load_fama_french(start, end).select("date", "mkt_rf", "smb", "hml", "rf")
        d = (asof_codes(daily, events)
             .join(factors, on="date", how="inner")
             .filter(pl.col("shrcd").is_in([10, 11]) & pl.col("exchcd").is_in([1, 2, 3])
                     & pl.col("ret").is_not_null() & (pl.col("ret") >= -1)
                     & pl.col("shrout").is_not_null() & (pl.col("shrout") != 0))
             .with_columns(pl.col("date").dt.truncate("1mo").alias("month"),
                 (pl.col("ret") - pl.col("rf")).alias("y"),
                 (pl.col("vol") / (pl.col("shrout") * 1000)).alias("daily_turnover")))
        turn = d.group_by("permno", "month").agg(pl.col("daily_turnover").sum().alias("turnover"))
        monthly = sfd.load_crsp_monthly(start, end,
            ["date", "permno", "ret", "prc", "shrout"])
        mevents = events
        chars = (asof_codes(monthly, mevents)
            .filter(pl.col("shrcd").is_in([10, 11]) & pl.col("exchcd").is_in([1, 2, 3])
                    & pl.col("ret").is_not_null() & (pl.col("ret") >= -1)
                    & pl.col("shrout").is_not_null() & (pl.col("shrout") != 0))
            .with_columns(pl.col("date").dt.truncate("1mo").alias("month"),
                (pl.col("prc").abs() * pl.col("shrout")).alias("size"),
                (pl.col("exchcd") == 3).cast(pl.Float64).alias("nasdaq"))
            .join(turn, on=["permno", "month"], how="left"))
        chars = chars.with_columns(pl.col("ticker").str.strip_chars().str.to_uppercase())
        months = chars["month"].unique().sort().to_list()
        industry_map, _ = barra_industry_panel(months)
        unique_crsp_tickers = (chars.group_by("date", "ticker")
            .agg(pl.col("permno").n_unique().alias("_n_permno"))
            .filter(pl.col("_n_permno") == 1).select("date", "ticker"))
        chars = chars.join(unique_crsp_tickers, on=["date", "ticker"], how="inner")
        chars = chars.join(industry_map, on=["month", "ticker"], how="left")
        chars.write_parquet(out)

        # Daily sufficient statistics for residual skewness/volatility. Factors
        # and CRSP returns are both decimals in sf-quant.
        d = d.with_columns(pl.col("mkt_rf").alias("m"), pl.col("smb").alias("s"), pl.col("hml").alias("h"),
                           pl.lit(1.0).alias("c"))
        z = [pl.col(c) for c in ("y", "c", "m", "s", "h")]
        sums = d.group_by("permno", "month").agg([
            (z[i] * z[j] * z[k]).sum().alias(name)
            for (i, j, k), name in zip(L._MONO, L._MONO_COLS)
        ] + [pl.col("ret").count().alias("total_n"), pl.col("ret").sum().alias("total_s1"),
             (pl.col("ret") ** 2).sum().alias("total_s2"), (pl.col("ret") ** 3).sum().alias("total_s3")])
        sums.write_parquet(sums_out)
        print(f"prepared CRSP inputs {year}: {d.height:,} matched daily rows", flush=True)


def build_moments() -> pl.DataFrame:
    MOMENT_DIR.mkdir(parents=True, exist_ok=True)
    output = []
    for year in range(1968, END_YEAR + 1):
        moments_out = MOMENT_DIR / f"moments_{year}.parquet"
        if moments_out.exists():
            try:
                if {"iv", "is"}.issubset(pl.scan_parquet(moments_out).collect_schema().names()):
                    output.append(pl.read_parquet(moments_out))
                    continue
            except Exception:
                pass
        paths = [MOMENT_DIR / f"sums_{y}.parquet" for y in range(max(START_YEAR, year - 5), year + 1)]
        if not all(p.exists() for p in paths):
            raise FileNotFoundError(f"Missing monthly sufficient statistics for label year {year}; run build_monthly_inputs first")
        x = pl.concat([pl.read_parquet(p) for p in paths]).sort("permno", "month")
        x = x.with_columns(*[
            pl.col(c).rolling_sum_by("month", window_size="60mo", min_samples=1).over("permno").alias(c)
            for c in [*L._MONO_COLS, *TOTAL_MOMENT_COLS]
        ]).filter(pl.col("month").dt.year() == year)
        mat = x.select(L._MONO_COLS).to_numpy()
        iv, is_ = L.ff3_resid_moments(mat, MIN_DAYS)
        moments = (x.select("permno", "month", "total_n", "total_s1", "total_s2", "total_s3")
            .select("permno", "month")
            .with_columns(pl.Series("iv", iv).fill_nan(None), pl.Series("is", is_).fill_nan(None)))
        moments.write_parquet(moments_out)
        output.append(moments)
        print(f"computed rolling FF3 moments {year}: {moments.height:,} stock-months", flush=True)
    result = pl.concat(output).sort("permno", "month")
    result.write_parquet(OUT / "ff3_residual_moments.parquet")
    return result


def build_features() -> pl.DataFrame:
    cached = OUT / "feature_panel_barra_common_sectors_v2.parquet"
    if cached.exists():
        return pl.read_parquet(cached)
    chars = pl.concat([pl.read_parquet(p) for p in sorted(MONTHLY_DIR.glob("inputs_*.parquet"))])
    moments = pl.read_parquet(OUT / "ff3_residual_moments.parquet")
    chars = chars.sort("permno", "month")
    mom = (chars.with_columns(
            pl.col("ret").log1p().rolling_sum_by("month", window_size="11mo", min_samples=11)
            .over("permno").alias("_mom_log"))
        .select("permno", pl.col("month").dt.offset_by("1mo").alias("month"),
                (pl.col("_mom_log").exp() - 1).alias("mom")))
    p = chars.join(moments, on=["permno", "month"], how="left").join(
        mom, on=["permno", "month"], how="left").sort("permno", "month")
    # Month-specific NYSE/AMEX/NASDAQ universe size terciles.
    p = p.with_columns(
        pl.col("size").rank("ordinal").over("month").alias("_rank"),
        pl.len().over("month").alias("_n"))
    p = p.with_columns(((pl.col("_rank") - 1) * 3 // pl.col("_n")).clip(0, 2).alias("_tercile"))
    p = p.with_columns((pl.col("_tercile") == 0).cast(pl.Float64).alias("small"),
                       (pl.col("_tercile") == 1).cast(pl.Float64).alias("med"))
    sectors, _, _ = common_sector_factors()
    p = p.with_columns(*[
        (pl.col("industry") == i).cast(pl.Float64).alias(f"industry_{i}")
        for i in range(len(sectors))
    ])
    p.write_parquet(cached)
    return p


def run_regressions() -> pl.DataFrame:
    p = build_features()
    # For each outcome month t, predictors are dated t-60. No prediction of
    # returns or portfolio sorts are performed in this first-stage script.
    features = ["is", "iv", "mom", "turnover", "nasdaq", "small", "med"]
    industry_cols = [c for c in p.columns if c.startswith("industry_")]
    lag = p.select("permno", pl.col("month").dt.offset_by("60mo"),
                   *[pl.col(c).alias(f"{c}_lag") for c in [*features, *industry_cols]])
    panel = p.join(lag, on=["permno", "month"], how="inner")
    columns = [f"{c}_lag" for c in features] + [f"{c}_lag" for c in industry_cols]
    # Keep all estimable training cross-sections for signal construction. The
    # Table 2 comparison below is restricted to BM&V's baseline dates.
    panel = panel.filter(pl.col("month").is_between(dt.date(1973, 1, 1), dt.date(2019, 12, 1)))
    rows = []
    for (month,), g in sorted(panel.partition_by("month", as_dict=True).items()):
        obs = (g.drop_nulls(["is", *columns])
               .filter((pl.col("turnover_lag") > 0)
                       & pl.all_horizontal([pl.col(c).is_finite() for c in ["is", *columns]])))
        if obs.height <= len(columns) + 2:
            continue
        # A full set of observed industry indicators supplies the intercept.
        # This avoids a fixed reference sector disappearing in some months.
        model_cols = [c for c in columns
                      if not c.startswith("industry_") or obs[c].sum() > 0]
        X = obs.select(model_cols).to_numpy()
        if np.linalg.matrix_rank(X) < X.shape[1]:
            continue
        fit = sm.OLS(obs["is"].to_numpy(), X).fit()
        names = model_cols
        rows.extend({"month": month, "term": term, "coefficient": float(coef),
                     "t_stat_ols": float(t), "p_value_ols": float(pv),
                     "n": obs.height, "adj_r2": float(fit.rsquared_adj)}
                    for term, coef, t, pv in zip(names, fit.params, fit.tvalues, fit.pvalues))
    coefs = pl.DataFrame(rows)
    coefs.write_csv(OUT / "monthly_coefficients_barra_common_sectors.csv")
    paper_coefs = coefs.filter(pl.col("month").is_between(dt.date(1988, 1, 1), dt.date(2005, 12, 1)))
    vars_ = paper_coefs.group_by("term").agg(
        pl.col("coefficient").mean().alias("mean_coefficient"),
        pl.col("month").n_unique().alias("months"),
        pl.col("n").mean().alias("mean_n"), pl.col("adj_r2").mean().alias("mean_adj_r2"))
    sig = (paper_coefs.join(vars_.select("term", "mean_coefficient"), on="term")
           .with_columns((pl.col("coefficient") * pl.col("mean_coefficient") > 0).alias("sign_match"),
                         (pl.col("p_value_ols") < .05).alias("significant_5pct"))
           .group_by("term").agg((pl.col("sign_match") & pl.col("significant_5pct")).mean()
                                  .alias("paper_comparable_pctsig")))
    summary = vars_.join(sig, on="term", how="left")
    summary.write_csv(OUT / "summary_barra_common_sectors.csv")
    return summary


def main() -> None:
    configure_data()
    OUT.mkdir(parents=True, exist_ok=True)
    build_monthly_inputs()
    build_moments()
    summary = run_regressions()
    sectors, first_exposure_year, last_exposure_year = common_sector_factors()
    spec = {"universe": "CRSP share codes 10/11; exchange codes 1/2/3",
            "regression_months": "1973-01 through 2019-12 where estimable",
            "paper_comparison_months": "1988-01 through 2005-12 (BM&V Table 2 baseline comparison)",
            "target": "60-calendar-month rolling FF3 residual skewness",
            "predictor_month": "outcome month minus 60 calendar months; coefficients indexed by outcome month and applied to current-month features",
            "moment_minimum": MIN_DAYS,
            "exposure_years": f"{first_exposure_year}-{last_exposure_year}",
            "common_sector_factors": sectors,
            "industry_controls": "all sector factors present in every pre-2020 exposure partition; month-end exposures joined by unique date/ticker; largest positive exposure; full observed industry indicators with no intercept; proxy for FF17",
            "coefficient_significance": "monthly OLS p<0.05 share with sign matching average; comparable to paper Table 2 %sig"}
    (OUT / "specification.json").write_text(json.dumps(spec, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
