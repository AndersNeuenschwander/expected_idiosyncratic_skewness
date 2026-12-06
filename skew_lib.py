"""Expected idiosyncratic skewness (Boyer, Mitton & Vorkink 2010, RFS 23:169-202) on Silver Fund data.

Pipeline (all monthly; t = a month, "month_end" = its last trading day):
  1. monthly_panel  : per (barrid, month) sums of daily Barra specific returns + month-end characteristics
  2. add_moments    : idiosyncratic vol `iv` and skewness `is` over the last T months (paper eq. 1-2),
                      1-month vol `iv_1m`, momentum `mom` (months t-12..t-2), size terciles
  3. expected_skew  : each month t, OLS of is_t on variables dated t-T (eq. 3, Table 2 model 6 minus
                      turnover/NASDAQ), then E_t[is] = coefs_t . variables_t (eq. 4). score = -z(E_t[is])
  4. tests          : value-weighted quintile sorts on month t+1 returns, CAPM/FF3 alphas, monthly rank ICs
  5. backtest_path  : monthly long-only / long-short active books at a 5% TE cap (fund version)

Timing: everything at month t uses data through the close of month_end(t); weights formed at month_end(t)
earn the compounded return of month t+1. sf-quant does not lag for us; the t -> t+1 shift is in `ret_next`.
Units: decimal everywhere (sf-quant's percent returns/specific risk are divided by 100 on load).
"""

import datetime as dt
import os
import re
from pathlib import Path

import numpy as np
import polars as pl

from project_config import (
    RESULTS_DIR, TRAIN_START, TRAIN_END, configure_data,
    read_training_parquet, training_range,
)

configure_data()

IC = 0.05          # Grinold-Kahn IC used to scale scores into alphas (fund convention)
TARGET_TE = 0.05   # annual active risk cap
COST_BPS = 10.0    # one-way cost per unit of turnover
MIN_FRAC = 0.8     # share of the window's ~21*T trading days a stock needs for is/iv
WINSOR = 0.01      # cross-sectional winsorization of regressors and E[is]

ASSET_COLS = ["date", "barrid", "return", "specific_return", "specific_risk", "market_cap",
              "predicted_beta", "in_universe"]
REGRESSORS = ["is", "iv", "mom", "small", "medium"]  # + one-hot industry dummies (no intercept)
RESIDS = ["barra", "ff3"]  # where the idiosyncratic residual comes from (see add_moments)

# FF3 residual moments: z = [y, 1, mkt_rf, smb, hml] with y = daily excess return. Every monomial of degree 3
# in z (35 of them; the constant 1 makes these include all lower-degree sums) is summed per stock-month.
# Rolling those sums over T months gives X'X, X'y, sum e^2 and sum e^3 of the window's OLS fit exactly.
_Z = ["y", "c", "m", "s", "h"]
_MONO = [(i, j, k) for i in range(5) for j in range(i, 5) for k in range(j, 5)]
_MONO_COLS = [f"z_{_Z[i]}{_Z[j]}{_Z[k]}" for i, j, k in _MONO]


def tag(T: int, resid: str = "barra") -> str:
    """File tag: T60 for the Barra-residual signal (original names), T60_ff3 for the FF3-residual one."""
    return f"T{T}" if resid == "barra" else f"T{T}_{resid}"


# ---------------------------------------------------------------- data

def data_years(table: str = "assets") -> list[int]:
    """Years with a parquet file for `table` in the research database."""
    base = Path(os.environ["ROOT"]) / "groups/grp_quant/database" / os.environ["DATABASE"] / table
    return sorted(int(m.group(1)) for f in base.glob("*.parquet")
                  if (m := re.search(r"(\d{4})\.parquet$", f.name))
                  and TRAIN_START.year <= int(m.group(1)) <= TRAIN_END.year)


def monthly_panel(first_year: int, last_year: int) -> pl.DataFrame:
    """One row per (barrid, month), loaded a year at a time to keep memory small.

    n, s1, s2, s3 : count and sums of daily specific returns (and their squares/cubes) in the month
    ret           : compounded total return over the month;  n_ret: days with a return
    month_end     : last trading day of the month (market-wide);  alive: the stock has a row on it
    market_cap, specific_risk, predicted_beta, in_universe: values on the stock's last day in the month
    """
    import sf_quant.data as sfd

    first_year, last_year = max(first_year, TRAIN_START.year), min(last_year, TRAIN_END.year)
    if first_year > last_year:
        raise ValueError("No training years requested")
    parts = []
    for year in range(first_year, last_year + 1):
        d = sfd.load_assets(start=dt.date(year, 1, 1), end=dt.date(year, 12, 31), columns=ASSET_COLS)
        if d.is_empty():
            continue
        d = d.with_columns(
            pl.col("return", "specific_return", "specific_risk").truediv(100),
            pl.col("date").dt.truncate("1mo").alias("month"),
        ).sort("barrid", "date")
        month_end = d.group_by("month").agg(pl.col("date").max().alias("month_end"))
        e = pl.col("specific_return")
        m = d.group_by("barrid", "month").agg(
            e.count().alias("n"), e.sum().alias("s1"), (e**2).sum().alias("s2"), (e**3).sum().alias("s3"),
            pl.col("return").log1p().sum().alias("log_ret"), pl.col("return").count().alias("n_ret"),
            pl.col("date").max().alias("last_date"),
            pl.col("market_cap", "specific_risk", "predicted_beta", "in_universe").last(),
        )
        parts.append(m.join(month_end, on="month"))
        print(f"  {year}: {d.height:,} daily rows -> {m.height:,} stock-months", flush=True)
    return (
        pl.concat(parts)
        .with_columns(
            pl.when(pl.col("n_ret") > 0).then(pl.col("log_ret").exp() - 1).alias("ret"),
            (pl.col("last_date") == pl.col("month_end")).alias("alive"),
            pl.col("in_universe").fill_null(False),
        )
        .drop("last_date")
        .sort("barrid", "month")
    )


def month_end_industry(month_ends: list[dt.date]) -> pl.DataFrame:
    """date, barrid, industry: index into sfd.get_factor_names("sector") of the largest industry exposure."""
    import sf_quant.data as sfd

    inds = sfd.get_factor_names("sector")
    parts = []
    for year in sorted({d.year for d in month_ends}):
        days = [d for d in month_ends if d.year == year]
        x = sfd.load_exposures(start=min(days), end=max(days), in_universe=True,
                               columns=["date", "barrid", *inds]).filter(pl.col("date").is_in(days))
        cols = [pl.col(c).fill_null(0.0) for c in inds]
        parts.append(x.select(
            "date", "barrid",
            pl.when(pl.max_horizontal(cols) > 0).then(pl.concat_list(cols).list.arg_max()).alias("industry"),
        ))
        print(f"  industries {year}: {parts[-1].height:,} rows", flush=True)
    return pl.concat(parts).with_columns(pl.col("industry").cast(pl.Int32))


def build_panel(first_year: int, last_year: int) -> pl.DataFrame:
    """monthly_panel + month-end industry + next month's return (ret_next, the thing we predict)."""
    p = monthly_panel(first_year, last_year)
    month_ends = p["month_end"].unique().sort().to_list()
    p = p.join(month_end_industry(month_ends).rename({"date": "month_end"}), on=["month_end", "barrid"], how="left")
    nxt = p.select("barrid", pl.col("month").dt.offset_by("-1mo"), pl.col("ret").alias("ret_next"))
    return p.join(nxt, on=["barrid", "month"], how="left").sort("barrid", "month")


# ---------------------------------------------------------------- signal

def _winsor(c: str, by: str = "month") -> pl.Expr:
    x = pl.col(c)
    return x.clip(x.quantile(WINSOR).over(by), x.quantile(1 - WINSOR).over(by))


def ff3_sums(first_year: int, last_year: int) -> pl.DataFrame:
    """barrid, month, z_* : monthly sums of every degree-3 monomial of z = [y, 1, mkt_rf, smb, hml], with
    y = daily total return - rf (decimal). z_ccc is the day count. Days without FF factors are dropped."""
    import sf_quant.data as sfd

    first_year, last_year = max(first_year, TRAIN_START.year), min(last_year, TRAIN_END.year)
    if first_year > last_year:
        raise ValueError("No training years requested")
    parts = []
    for year in range(first_year, last_year + 1):
        start, end = dt.date(year, 1, 1), dt.date(year, 12, 31)
        d = sfd.load_assets(start=start, end=end, columns=["date", "barrid", "return"])
        ff = sfd.load_fama_french(start, end)
        if d.is_empty() or ff.is_empty():
            continue
        d = (d.drop_nulls("return").join(ff.select("date", "mkt_rf", "smb", "hml", "rf"), on="date", how="inner")
             .select("barrid", pl.col("date").dt.truncate("1mo").alias("month"),
                     (pl.col("return") / 100 - pl.col("rf")).alias("y"), pl.lit(1.0).alias("c"),
                     pl.col("mkt_rf").alias("m"), pl.col("smb").alias("s"), pl.col("hml").alias("h")))
        z = [pl.col(c) for c in _Z]
        m = d.group_by("barrid", "month").agg(
            [(z[i] * z[j] * z[k]).sum().alias(col) for (i, j, k), col in zip(_MONO, _MONO_COLS)])
        parts.append(m)
        print(f"  ff3 sums {year}: {d.height:,} daily rows -> {m.height:,} stock-months", flush=True)
    return pl.concat(parts).sort("barrid", "month")


def ff3_resid_moments(S: np.ndarray, min_n: float) -> tuple[np.ndarray, np.ndarray]:
    """S: (R, 35) window sums in _MONO_COLS order. Returns (iv, is) of the residuals e = y - x'b of the OLS fit
    of y on [1, mkt_rf, smb, hml] inside each window (NaN where N < min_n or the fit is degenerate).
    Uncentered residual moments use N-1 for volatility and N-2 for skewness (paper footnote 4);
    e = c'z, c = [1, -b]."""
    R = S.shape[0]
    iv, sk = np.full(R, np.nan), np.full(R, np.nan)
    n = S[:, _MONO.index((1, 1, 1))]
    rows = np.flatnonzero(np.nan_to_num(n) >= max(min_n, 10))
    from itertools import permutations

    for lo in range(0, len(rows), 100_000):
        r = rows[lo:lo + 100_000]
        T3 = np.empty((len(r), 5, 5, 5))
        for col, (i, j, k) in enumerate(_MONO):
            for a, b, c in set(permutations((i, j, k))):
                T3[:, a, b, c] = S[r, col]
        S2 = T3[:, :, :, 1]                       # sums of z_i z_j
        xtx, xty = S2[:, 1:, 1:], S2[:, 1:, 0]
        ok = np.linalg.cond(xtx) < 1e12
        b = np.zeros((len(r), 4))
        b[ok] = np.linalg.solve(xtx[ok], xty[ok][..., None])[..., 0]
        cvec = np.column_stack([np.ones(len(r)), -b])
        N = S2[:, 1, 1]
        m2 = np.einsum("ri,rij,rj->r", cvec, S2, cvec) / (N - 1)
        m3 = np.einsum("ri,rj,rk,rijk->r", cvec, cvec, cvec, T3) / (N - 2)
        good = ok & (m2 > 0)
        iv[r[good]] = np.sqrt(m2[good])
        sk[r[good]] = m3[good] / m2[good] ** 1.5
    return iv, sk


def add_moments(p: pl.DataFrame, T: int, resid: str = "barra", ff3: pl.DataFrame | None = None) -> pl.DataFrame:
    """Adds is, iv (T-month window), iv_1m, mom (t-12..t-2), small/medium (in-universe cap terciles).

    resid="barra": uncentered moments of daily Barra specific returns:
    m2 = S2/(N-1), m3 = S3/(N-2), following paper equations 1-2 and footnote 4.
    resid="ff3": the paper's definition. Residuals of each stock's OLS of daily excess return on the FF3
    factors inside the window (one regression per stock and window, solved from ff3_sums; see ff3_resid_moments).
    iv_1m uses the same residual definition (a one-month regression for ff3).
    Windows are by calendar month (rolling_sum_by), so a missing month shortens N instead of
    stretching the window. Footnote 4 adjustments also apply to one-month volatility.
    """
    win = f"{T}mo"

    def roll(c: str, w: str) -> pl.Expr:
        return pl.col(c).rolling_sum_by("month", window_size=w).over("barrid")

    p = p.sort("barrid", "month").with_columns(
        N=roll("n", win), S1=roll("s1", win), S2=roll("s2", win), S3=roll("s3", win),
        has_ret=(pl.col("n_ret") > 0).cast(pl.Int32),
    )
    m2 = pl.col("S2") / (pl.col("N") - 1)
    m3 = pl.col("S3") / (pl.col("N") - 2)
    ok = (pl.col("N") >= MIN_FRAC * 21 * T) & (pl.col("N") > 2) & (m2 > 0)
    p = p.with_columns(
        pl.when(ok).then(m3 / m2**1.5).alias("is"),
        pl.when(ok).then(m2.sqrt()).alias("iv"),
        pl.when(pl.col("n") >= 15).then((pl.col("s2") / (pl.col("n") - 1)).sqrt()).alias("iv_1m"),
        roll("log_ret", "11mo").alias("_lr11"),   # months t-10..t
        roll("has_ret", "11mo").alias("_n11"),
    )
    if resid == "ff3":
        if ff3 is None:
            raise ValueError("resid='ff3' needs the ff3_sums frame")
        f = (p.select("barrid", "month").join(ff3, on=["barrid", "month"], how="left").sort("barrid", "month")
             .with_columns([roll(c, win).alias(f"R{c}") for c in _MONO_COLS]))
        iv_w, is_w = ff3_resid_moments(f.select([f"R{c}" for c in _MONO_COLS]).to_numpy(), MIN_FRAC * 21 * T)
        iv_1, _ = ff3_resid_moments(f.select(_MONO_COLS).to_numpy(), 15)
        f = f.select("barrid", "month", pl.Series("_is", is_w).fill_nan(None), pl.Series("_iv", iv_w).fill_nan(None),
                     pl.Series("_iv1", iv_1).fill_nan(None))  # NaN -> null, like the Barra path
        p = (p.join(f, on=["barrid", "month"], how="left")
             .with_columns(pl.col("_is").alias("is"), pl.col("_iv").alias("iv"), pl.col("_iv1").alias("iv_1m"))
             .drop("_is", "_iv", "_iv1"))
    elif resid != "barra":
        raise ValueError(f"resid must be one of {RESIDS}")
    # value computed at month m covers m-10..m; moved to m+2 it covers (m+2)-12..(m+2)-2
    mom = p.select("barrid", pl.col("month").dt.offset_by("2mo"),
                   pl.when(pl.col("_n11") >= 8).then(pl.col("_lr11").exp() - 1).alias("mom"))
    p = p.join(mom, on=["barrid", "month"], how="left").drop("_lr11", "_n11", "has_ret", "N", "S1", "S2", "S3")

    # size terciles among in-universe names alive at month end
    elig = pl.col("in_universe") & pl.col("alive") & pl.col("market_cap").is_not_null()
    rank = pl.col("market_cap").rank("ordinal").over("month", "_e")
    cnt = pl.col("market_cap").count().over("month", "_e")
    tercile = ((rank - 1) * 3 // cnt)
    p = p.with_columns(_e=elig).with_columns(
        pl.when(pl.col("_e")).then(tercile).alias("_t")
    ).with_columns(
        (pl.col("_t") == 0).cast(pl.Float64).alias("small"),
        (pl.col("_t") == 1).cast(pl.Float64).alias("medium"),
    ).drop("_e", "_t")
    return p.with_columns(_winsor("is"), _winsor("iv"), _winsor("mom")).sort("barrid", "month")


def _design(df: pl.DataFrame, n_ind: int, suffix: str = "") -> np.ndarray:
    cont = df.select([f"{c}{suffix}" for c in REGRESSORS]).to_numpy()
    ind = np.eye(n_ind)[df[f"industry{suffix}"].to_numpy()]  # industry dummies act as the intercept
    return np.column_stack([cont, ind])


def fama_macbeth_summary(coefficients: pl.DataFrame, distributions: pl.DataFrame,
                        horizon: int) -> pl.DataFrame:
    """Equal-month coefficient means; IID and Newey-West t tests of those means.

    Use H-1 Bartlett lags for overlapping H-month moment windows, capped at
    months-1. These are time-series tests, not averages of cross-sectional t's.
    """
    import statsmodels.api as sm

    valid = coefficients.filter(pl.col("estimated") & pl.col("full_rank"))
    valid = valid.join(distributions.select("month", "residual_variance", "residual_mse"), on="month")
    rows = []
    for (term,), group in valid.partition_by("term", as_dict=True).items():
        group = group.sort("month")
        b = group["coefficient"].to_numpy()
        n = len(b)
        lags = min(horizon - 1, n - 1)
        se = float(b.std(ddof=1) / np.sqrt(n)) if n > 1 else float("nan")
        if n > 1:
            hac = sm.OLS(b, np.ones((n, 1))).fit(
                cov_type="HAC", cov_kwds={"maxlags": lags, "use_correction": True})
            se_hac, t_hac = float(hac.bse[0]), float(hac.tvalues[0])
        else:
            se_hac = t_hac = float("nan")
        months = group["month"].to_list()
        rows.append({
            "horizon_months": horizon, "resid_definition": group["resid_definition"][0],
            "term": term, "months": n, "first_month": months[0], "last_month": months[-1],
            "has_month_gaps": any((b.year-a.year)*12+b.month-a.month != 1
                                  for a, b in zip(months, months[1:])),
            "mean_coefficient": float(b.mean()), "std_error_mean_iid": se,
            "t_mean_iid": float(b.mean()/se) if se > 0 else float("nan"),
            "std_error_mean_hac": se_hac, "t_mean_hac": t_hac, "hac_lags": lags,
            "mean_residual_variance": group["residual_variance"].mean(),
            "mean_residual_mse": group["residual_mse"].mean(),
            "mean_adj_r2": group["adj_r2"].mean(), "mean_n_fit": group["n_fit"].mean(),
        })
    return pl.DataFrame(rows)


def expected_skew(p: pl.DataFrame, T: int, min_obs: int = 200,
                  diagnostics_out: Path | None = None, resid_name: str = "barra",
                  fit_filter_col: str | None = None) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Returns (signal, coefs).

    signal: month, month_end, barrid, is, iv, iv_1m, mom, E_skew, score + what the tests/backtest need.
    coefs : month, n_fit, adj_r2 and the average-able coefficients on REGRESSORS (compare to Table 2).
    Fit sample at t: in-universe at t-T with all lagged variables and is_t. Prediction sample at t:
    in-universe and alive at t with all current variables. Only information known at t is used.
    """
    import statsmodels.api as sm

    coefficient_rows, residual_frames, distribution_rows = [], [], []
    n_ind = int(p["industry"].max()) + 1
    lag_cols = [*REGRESSORS, "industry", "in_universe"]
    if fit_filter_col is not None:
        if fit_filter_col not in p.columns:
            raise ValueError(f"Missing fit-sample filter column: {fit_filter_col}")
        lag_cols.append(fit_filter_col)
    lagged = p.select("barrid", pl.col("month").dt.offset_by(f"{T}mo"),
                      *[pl.col(c).alias(f"{c}_lag") for c in lag_cols])
    fit = (p.select("barrid", "month", "is").join(lagged, on=["barrid", "month"], how="inner")
           .filter(pl.col("in_universe_lag") & (pl.col(f"{fit_filter_col}_lag") if fit_filter_col else pl.lit(True)))
           .drop_nulls(["is", *[f"{c}_lag" for c in REGRESSORS], "industry_lag"]))
    pred = p.filter(pl.col("in_universe") & pl.col("alive")).drop_nulls([*REGRESSORS, "industry"])

    fits = {m: g for (m,), g in fit.partition_by("month", as_dict=True).items()}
    out, rows = [], []
    for (month,), g in sorted(pred.partition_by("month", as_dict=True).items()):
        f = fits.get(month)
        if f is None or f.height < min_obs:
            continue
        X, y = _design(f, n_ind, "_lag"), f["is"].to_numpy()
        beta, _, rank, singular_values = np.linalg.lstsq(X, y, rcond=None)
        present = X[:, len(REGRESSORS):].sum(0) > 0
        k = len(REGRESSORS)
        # an industry with no fit observations gets the average industry effect, not 0
        beta[k:][~present] = beta[k:][present].mean()
        resid = y - X @ beta
        r2 = 1 - resid.var() / y.var() if y.var() > 0 else float("nan")
        dof = len(y) - rank
        adj_r2 = 1 - (1 - r2) * (len(y) - 1) / dof if dof > 0 else float("nan")
        rows.append({"month": month, "n_fit": len(y), "rank": int(rank), "df_resid": int(dof),
                     "adj_r2": adj_r2,
                     **{f"b_{c}": b for c, b in zip(REGRESSORS, beta[:k])}})
        if diagnostics_out is not None:
            # Exclude absent industry columns when estimating uncertainty. Their
            # prediction coefficients above are imputed, not regression estimates.
            active = np.r_[np.ones(k, dtype=bool), present]
            xa = X[:, active]
            ols = sm.OLS(y, xa, hasconst=True).fit()
            robust = ols.get_robustcov_results(cov_type="HC3")
            identified = rank == xa.shape[1] and dof > 0
            names = [*REGRESSORS, *[f"industry_{j}" for j in range(n_ind)]]
            position = 0
            for j, name in enumerate(names):
                estimated = bool(active[j])
                valid = estimated and identified
                coefficient_rows.append({
                    "month": month, "horizon_months": T, "resid_definition": resid_name,
                    "term": name, "coefficient": float(beta[j]), "estimated": estimated,
                    "full_rank": bool(identified), "n_fit": len(y), "rank": int(rank),
                    "df_resid": int(dof), "adj_r2": adj_r2,
                    "std_error_ols": float(ols.bse[position]) if valid else None,
                    "t_ols": float(ols.tvalues[position]) if valid else None,
                    "std_error_hc3": float(robust.bse[position]) if valid else None,
                    "t_hc3": float(robust.tvalues[position]) if valid else None,
                })
                if estimated:
                    position += 1
            residual_frames.append(f.select("month", "barrid").with_columns(
                pl.lit(T).alias("horizon_months"), pl.lit(resid_name).alias("resid_definition"),
                pl.Series("observed_skew", y), pl.Series("fitted_skew", y - resid),
                pl.Series("regression_residual", resid)))
            distribution_rows.append({
                "month": month, "horizon_months": T, "resid_definition": resid_name,
                "n_fit": len(y), "rank": int(rank), "df_resid": int(dof),
                "r2": r2, "adj_r2": adj_r2, "mean": float(resid.mean()),
                "std": float(resid.std(ddof=1)),
                "residual_variance": float(resid.var(ddof=1)),
                "residual_mse": float(resid @ resid / dof) if dof > 0 else float("nan"),
                "rmse": float(np.sqrt(np.mean(resid**2))),
                **{name: float(np.quantile(resid, q)) for name, q in
                   [("min", 0), ("p01", .01), ("p05", .05), ("p25", .25),
                    ("median", .5), ("p75", .75), ("p95", .95), ("p99", .99), ("max", 1)]},
            })
        out.append(g.with_columns(pl.Series("E_skew", _design(g, n_ind) @ beta)))
        if len(rows) % 24 == 0:
            print(f"  T={T}: {month:%Y-%m} fit {len(y):,} names, adj R2 {rows[-1]['adj_r2']:.3f}", flush=True)

    if not out:
        raise ValueError(f"No eligible expected-skewness regressions for T={T}")
    if diagnostics_out is not None:
        diagnostics_out = Path(diagnostics_out)
        diagnostics_out.mkdir(parents=True, exist_ok=True)
        tg = tag(T, resid_name)
        pl.DataFrame(coefficient_rows).write_csv(diagnostics_out / f"regression_coefficients_{tg}.csv")
        pl.concat(residual_frames).write_csv(diagnostics_out / f"regression_residuals_{tg}.csv")
        distributions = pl.DataFrame(distribution_rows)
        distributions.write_csv(diagnostics_out / f"regression_residual_distribution_{tg}.csv")
        fama_macbeth_summary(pl.DataFrame(coefficient_rows), distributions, T).write_csv(
            diagnostics_out / f"regression_fama_macbeth_summary_{tg}.csv")

    e = pl.col("_e")
    sig = (pl.concat(out).with_columns(_winsor("E_skew").alias("_e"))
           .with_columns((-(e - e.mean().over("month")) / e.std().over("month")).alias("score")))
    keep = ["month", "month_end", "barrid", "is", "iv", "iv_1m", "mom", "small", "medium", "industry",
            "E_skew", "score", "market_cap", "specific_risk", "predicted_beta", "ret", "ret_next"]
    return sig.select(keep).sort("month", "barrid"), pl.DataFrame(rows)


# ---------------------------------------------------------------- tests

def monthly_ff(first: dt.date, last: dt.date) -> pl.DataFrame:
    """month, mkt_rf, smb, hml, rmw, cma, rf, mom: compounded monthly factor returns (decimal).

    mom is the Barra momentum style factor return (percent daily in sf-quant), standing in for UMD.
    """
    import sf_quant.data as sfd

    first, last = training_range(first, last)
    ff = sfd.load_fama_french(first, last)
    mom_name = next(f for f in sfd.get_factor_names("style") if "MOMENTUM" in f)
    bm = sfd.load_factors(first, last, factors=[mom_name]).select(
        "date", (pl.col(mom_name) / 100).alias("mom"))
    cols = ["mkt_rf", "smb", "hml", "rmw", "cma", "rf", "mom"]
    return (ff.join(bm, on="date", how="left")
            .group_by(pl.col("date").dt.truncate("1mo").alias("month"))
            .agg([(pl.col(c).fill_null(0).log1p().sum().exp() - 1).alias(c) for c in cols])
            .sort("month"))


def quintile_sorts(sig: pl.DataFrame, col: str, value_weighted: bool = True, n: int = 5) -> pl.DataFrame:
    """month (= realization month t+1), q1..qn, spread = q1 - qn (low `col` minus high `col`)."""
    s = sig.drop_nulls([col, "market_cap"]).filter(pl.col("market_cap") > 0)
    # Assign portfolios before observing next-month return availability. Returns
    # below are conditional on observed returns; stage-specific exports report coverage.
    rank = pl.col(col).rank("ordinal").over("month")
    cnt = pl.col(col).count().over("month")
    w = pl.col("market_cap") if value_weighted else pl.lit(1.0)
    ports = (
        s.with_columns(((rank - 1) * n // cnt + 1).alias("q"), w.alias("w"))
        .group_by("month", "q")
        .agg(((pl.col("w") * pl.col("ret_next")).sum() /
              pl.col("w").filter(pl.col("ret_next").is_not_null()).sum()).alias("r"))
        .with_columns(pl.col("month").dt.offset_by("1mo"), pl.format("q{}", pl.col("q")).alias("q"))
        .pivot(on="q", index="month", values="r")
        .sort("month")
    )
    return ports.select("month", *[f"q{i}" for i in range(1, n + 1)]).with_columns(
        (pl.col("q1") - pl.col(f"q{n}")).alias("spread"))


def alpha_table(ports: pl.DataFrame, ff: pl.DataFrame, cols: list[str]) -> pl.DataFrame:
    """Mean, CAPM, FF3 and FF5+MOM alphas (% per month) with t-stats. Quintile columns (q1, q2, ...)
    use excess returns; spreads and active returns are self-financing, so rf is not subtracted."""
    import statsmodels.api as sm

    df = ports.join(ff, on="month", how="inner").drop_nulls()
    models = {"capm": ["mkt_rf"], "ff3": ["mkt_rf", "smb", "hml"],
              "ff5_mom": ["mkt_rf", "smb", "hml", "rmw", "cma", "mom"]}
    rows = []
    for c in cols:
        y = df[c].to_numpy() - (df["rf"].to_numpy() if re.fullmatch(r"q\d+", c) else 0)
        row = {"portfolio": c, "months": len(y), "mean_%": 100 * df[c].mean(),
               "t_mean": df[c].mean() / df[c].std() * len(y) ** 0.5}
        for name, f in models.items():
            res = sm.OLS(y, sm.add_constant(df.select(f).to_numpy())).fit()
            row[f"{name}_alpha_%"], row[f"{name}_t"] = 100 * res.params[0], res.tvalues[0]
        rows.append(row)
    return pl.DataFrame(rows).with_columns(pl.selectors.float().round(3))


def monthly_ic(sig: pl.DataFrame, col: str = "score") -> pl.DataFrame:
    """month (realization), ic: Spearman corr of `col` at t with the return over month t+1."""
    return (sig.drop_nulls([col, "ret_next"])
            .group_by("month").agg(pl.corr(col, "ret_next", method="spearman").alias("ic"), pl.len().alias("n"))
            .with_columns(pl.col("month").dt.offset_by("1mo")).sort("month"))


def residualize(sig: pl.DataFrame, col: str, on: str, name: str) -> pl.DataFrame:
    """Adds `name`: z-score of `col` after removing its per-month linear fit on `on`."""
    s, x = pl.col(col), pl.col(on)
    b = pl.cov(col, on).over("month") / x.var().over("month")
    r = s - s.mean().over("month") - b * (x - x.mean().over("month"))
    return sig.with_columns(r.alias(name)).with_columns(
        ((pl.col(name) - pl.col(name).mean().over("month")) / pl.col(name).std().over("month")).alias(name))


def ic_stats(ics: pl.DataFrame) -> dict:
    s = ics["ic"].drop_nulls().drop_nans()
    return {"mean_ic": round(s.mean(), 4), "t_stat": round(s.mean() / s.std() * s.len() ** 0.5, 2),
            "hit_rate": round((s > 0).mean(), 2), "months": s.len()}


# ---------------------------------------------------------------- optimization (from botq/botq_lib.py)

def add_alt_scores(sig: pl.DataFrame) -> pl.DataFrame:
    """Alternative scores (all z-scored per month, oriented so high = high expected return):
    score_is      -z(lagged realized skew `is`): the raw-skew signal, no regression
    score_iv1m    -z(1-month idiosyncratic vol): the Ang et al. IVOL puzzle on its own
    score_ex_ivol  score after removing its per-month linear fit on iv_1m"""
    def negz(c: str) -> pl.Expr:
        x = pl.col(c)
        return -(x - x.mean().over("month")) / x.std().over("month")

    out = sig.with_columns(_winsor("is").alias("_isw"), _winsor("iv_1m").alias("_ivw"))
    out = out.with_columns(negz("_isw").alias("score_is"), negz("_ivw").alias("score_iv1m")).drop("_isw", "_ivw")
    return residualize(out, "score", "iv_1m", "score_ex_ivol")


def smooth_score(sig: pl.DataFrame, col: str, months: int) -> pl.DataFrame:
    """Replaces `col` with the mean of its last `months` monthly values per barrid (calendar window), re-z-scored
    per month. Slows the signal down to cut turnover; months=1 returns sig unchanged."""
    if months <= 1:
        return sig
    x = pl.col("_sm")
    return (sig.sort("barrid", "month")
            .with_columns(pl.col(col).rolling_mean_by("month", window_size=f"{months}mo").over("barrid").alias("_sm"))
            .with_columns(((x - x.mean().over("month")) / x.std().over("month")).alias(col)).drop("_sm"))


def backtest_input(sig: pl.DataFrame, panel: pl.DataFrame, signal: str = "score") -> pl.DataFrame:
    """date (month_end), barrid, alpha, predicted_beta, benchmark_weight, ret_next for every in-universe,
    alive name with a risk model. alpha = IC * sig[signal] * specific_risk. Unscored names keep alpha 0 so
    they stay in the universe. Benchmark = market-cap weights over that set (what sfd.load_benchmark does
    over in_universe)."""
    uni = panel.filter(pl.col("in_universe") & pl.col("alive")).drop_nulls(["predicted_beta", "specific_risk", "market_cap"])
    uni = uni.filter(pl.col("month").is_between(sig["month"].min(), sig["month"].max()))
    return (
        uni.select("month", "month_end", "barrid", "specific_risk", "predicted_beta", "market_cap", "ret_next")
        .join(sig.select("month", "barrid", pl.col(signal).alias("score")), on=["month", "barrid"], how="left")
        .with_columns(
            (IC * pl.col("score") * pl.col("specific_risk")).fill_nan(None).fill_null(0.0).alias("alpha"),
            (pl.col("market_cap") / pl.col("market_cap").sum().over("month")).alias("benchmark_weight"),
        )
        .select(pl.col("month_end").alias("date"), "barrid", "alpha", "predicted_beta", "benchmark_weight", "ret_next")
        .sort("date", "barrid")
    )


def solve_active(alphas, betas, X, F, D, target: float = TARGET_TE, bench=None, max_gross: float | None = None,
                 h_prev=None, kappa: float = 0.0):
    """max a'h - kappa |h - h_prev|_1  s.t.  1'h = 0, beta'h = 0, h'(XFX' + diag D)h <= target^2
    [, h >= -bench] [, sum|h| <= max_gross].

    Same as botq_lib.solve_active without the factor-neutral option: missing specific variances are floored
    at the median, F is made PSD, alphas are rescaled for conditioning, SCS backs up CLARABEL.
    kappa (alpha units, annual decimal) charges a linear cost on trades away from h_prev, so a trade happens
    only when its alpha gain beats the cost. A signal that lasts a fraction f of a year earns about
    alpha * sqrt(f), so a one-way cost c is covered when alpha > c / sqrt(f): kappa ~ c / sqrt(f).
    Returns (h or None, solver, status).
    """
    import cvxpy as cp

    D = np.where(D > 0, D, np.median(D[D > 0]))
    eigval, eigvec = np.linalg.eigh((F + F.T) / 2)
    loadings = X @ (eigvec * np.sqrt(np.clip(eigval, 0.0, None)))
    scale = np.abs(alphas).max()
    a = alphas / scale if scale > 0 else alphas

    h = cp.Variable(len(alphas))
    risk = cp.sum_squares(loadings.T @ h) + cp.sum(cp.multiply(D, cp.square(h)))
    constraints = [risk <= target**2, np.ones(len(alphas)) @ h == 0, betas @ h == 0]
    if bench is not None:
        constraints.append(h >= -bench)
    if max_gross is not None:
        constraints.append(cp.norm1(h) <= max_gross)
    objective = a @ h
    if kappa > 0:
        prev = np.zeros(len(alphas)) if h_prev is None else h_prev
        objective = objective - (kappa / scale if scale > 0 else kappa) * cp.norm1(h - prev)
    problem = cp.Problem(cp.Maximize(objective), constraints)
    status = "not solved"
    for solver in ("CLARABEL", "SCS"):
        try:
            problem.solve(solver=solver)
            status = problem.status
            if status in ("optimal", "optimal_inaccurate") and h.value is not None:
                return h.value, solver, status
        except cp.error.SolverError as err:
            status = str(err)[:80]
    return None, None, status


def backtest_path(data: pl.DataFrame, long_only: bool, target: float = TARGET_TE,
                  max_gross: float | None = None, label: str = "", kappa: float = 0.0) -> pl.DataFrame:
    """One solve per rebalance date, in order (each starts from the previous holdings for the kappa cost).
    Output: date, barrid, weight (active h), active_risk, solver. A date with no solution keeps the
    previous holdings."""
    import sf_quant.data as sfd

    held: dict[str, float] = {}
    out = []
    dates = data["date"].unique().sort().to_list()
    for i, date_ in enumerate(dates, 1):
        sub = data.filter(pl.col("date") == date_).sort("barrid")
        ids = sub["barrid"].to_list()
        try:
            X, F, D = sfd.construct_factor_model_components(date_, ids)
            h, solver, status = solve_active(
                sub["alpha"].to_numpy(), sub["predicted_beta"].to_numpy(), X, F, D, target,
                bench=sub["benchmark_weight"].to_numpy() if long_only else None, max_gross=max_gross,
                h_prev=np.array([held.get(b, 0.0) for b in ids]), kappa=kappa)
        except Exception as err:
            h, solver, status = None, None, f"{type(err).__name__}: {err}"
        if h is None:
            print(f"{label} {date_}: no solution ({status}); previous holdings kept", flush=True)
            if held:
                out.append(pl.DataFrame({"barrid": list(held), "weight": list(held.values())}).with_columns(
                    pl.lit(date_).alias("date"), pl.lit(None, pl.Float64).alias("active_risk"), pl.lit("held").alias("solver")))
            continue
        h = np.where(np.abs(h) < 1e-7, 0.0, h)
        held = dict(zip(ids, h))
        xh = X.T @ h
        active_risk = float(np.sqrt(xh @ F @ xh + np.sum(D * h**2)))
        out.append(pl.DataFrame({"barrid": ids, "weight": h}).with_columns(
            pl.lit(date_).alias("date"), pl.lit(active_risk).alias("active_risk"), pl.lit(solver).alias("solver")))
        if i % 12 == 0 or i == len(dates):
            print(f"{label}: {i}/{len(dates)} dates", flush=True)
    return pl.concat(out).select("date", "barrid", "weight", "active_risk", "solver").sort("date", "barrid")


# ---------------------------------------------------------------- performance (monthly)

def turnover(weights: pl.DataFrame) -> pl.DataFrame:
    """date, turnover = sum |h_t - h_{t-1}| (entries and exits included)."""
    rebs = weights["date"].unique().sort()
    nxt = pl.DataFrame({"date": rebs[:-1], "next": rebs[1:]})
    prev = weights.join(nxt, on="date").select(pl.col("next").alias("date"), "barrid", pl.col("weight").alias("w_prev"))
    return (weights.select("date", "barrid", "weight")
            .join(prev, on=["date", "barrid"], how="full", coalesce=True)
            .group_by("date")
            .agg((pl.col("weight").fill_null(0) - pl.col("w_prev").fill_null(0)).abs().sum().alias("turnover"))
            .sort("date"))


def monthly_active(weights: pl.DataFrame, data: pl.DataFrame, cost_bps: float = COST_BPS) -> pl.DataFrame:
    """month (realization), gross, cost, net, gross_lev, turnover, active_risk (ex ante).
    Weights set at month_end(t) earn ret_next (month t+1); no drift within the month."""
    return (
        weights.join(data.select("date", "barrid", "ret_next"), on=["date", "barrid"], how="left")
        .group_by("date")
        .agg((pl.col("weight") * pl.col("ret_next").fill_null(0.0)).sum().alias("gross"),
             pl.col("weight").abs().sum().alias("gross_lev"), pl.col("active_risk").first(),
             pl.col("ret_next").is_not_null().sum().alias("_n"))
        .filter(pl.col("_n") > 0)  # the last rebalance has no realized month yet
        .join(turnover(weights), on="date")
        .with_columns((pl.col("turnover") * cost_bps / 1e4).alias("cost"),
                      pl.col("date").dt.truncate("1mo").dt.offset_by("1mo").alias("month"))
        .with_columns((pl.col("gross") - pl.col("cost")).alias("net"))
        .select("month", "date", "gross", "cost", "net", "gross_lev", "turnover", "active_risk")
        .sort("month")
    )


def post_checks(weights: pl.DataFrame, data: pl.DataFrame) -> pl.DataFrame:
    """Manual p. 43/46 checks per date: sum h ~ 0, beta'h ~ 0, ex-ante TE, min fund weight b + h (>= 0 long-only)."""
    return (weights.join(data.select("date", "barrid", "predicted_beta", "benchmark_weight"), on=["date", "barrid"], how="left")
            .group_by("date")
            .agg(pl.col("weight").sum().alias("sum_h"),
                 (pl.col("weight") * pl.col("predicted_beta")).sum().alias("beta_h"),
                 pl.col("active_risk").first().alias("te"),
                 (pl.col("benchmark_weight").fill_null(0) + pl.col("weight")).min().alias("min_fund_w"))
            .sort("date"))


def perf_summary(m: pl.DataFrame, cols: list[str]) -> pl.DataFrame:
    """Annualized mean, TE (vol), IR, max log drawdown, hit rate from monthly returns."""
    rows = []
    for c in cols:
        r = m[c].drop_nulls()
        lc = r.log1p().cum_sum()
        rows.append({"series": c, "ann_return_%": 100 * r.mean() * 12, "ann_vol_%": 100 * r.std() * 12**0.5,
                     "IR": r.mean() / r.std() * 12**0.5, "max_log_dd_%": 100 * (lc - lc.cum_max()).min(),
                     "hit_rate": (r > 0).mean(), "months": r.len()})
    return pl.DataFrame(rows).with_columns(pl.selectors.float().round(2))
