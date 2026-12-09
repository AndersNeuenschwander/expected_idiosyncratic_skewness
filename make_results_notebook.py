"""Writes results_overview.ipynb: tables and charts for every output of Andy's pipeline (run on Fulton from
~/Projects/eis_andy). Each section shows 'not ready yet' until its job has written its files."""
import json
from pathlib import Path

CELLS = []


def md(text):
    CELLS.append({"cell_type": "markdown", "id": f"c{len(CELLS)}", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)})


def code(text):
    CELLS.append({"cell_type": "code", "id": f"c{len(CELLS)}", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": text.strip("\n").splitlines(keepends=True)})


md("""
# Expected idiosyncratic skewness: results overview

Everything here is read from files written by Andy's code (`~/Projects/eis_andy`). Run all cells; a section says
*not ready yet* until its Slurm job has finished. Returns are gross (no trading costs).

| Section | Job | What it answers |
|---|---|---|
| 1. Boyer replication | `andy_boyer` | Do we reproduce Boyer's regressions, his forecasts (correlation), and his quintile spreads? |
| 2. Expected-skewness regressions | `eis_daily_signal`, `eis_pooled_signal` | Daily refits vs the monthly pooled Fama-MacBeth version |
| 3. Fund backtests | `eis_active_par` + finalize | Active return and IR at a 5% tracking-error target |
""")

code("""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import polars as pl
from IPython.display import Markdown, display

pl.Config.set_tbl_rows(40).set_tbl_cols(30).set_tbl_width_chars(250).set_fmt_float("mixed")
plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.3})

SNAP = Path("results_snapshot")   # committed copy of the aggregated results (export_results_snapshot.py)
USE_SNAPSHOT = not Path("boyer_replication/results").exists() and SNAP.exists()
if USE_SNAPSHOT:
    BOYER, DAILY_CACHE, POOLED_CACHE = SNAP / "boyer", SNAP / "daily_signal_cache", SNAP / "pooled_signal_cache"
    BT = {k: SNAP / "backtests" / k for k in ["T60_price5_russell", "T60_monthly_pooled", "ff3_model4"]}
else:
    BOYER, RES = Path("boyer_replication/results"), Path("results/train_2000_2019")
    DAILY_CACHE = RES / "active_backtests_T60/daily_signal_cache"
    POOLED_CACHE = RES / "active_backtests_T60/monthly_pooled_signal_cache"
    BT = {k: RES / f"active_backtest_results_{k}" for k in ["T60_price5_russell", "T60_monthly_pooled", "ff3_model4"]}
print("reading", "results_snapshot/ (committed copy)" if USE_SNAPSHOT else "live results folders")
M4 = BOYER / "model4"   # CRSP FF3 model 4 (no industries), 1995-2019: boyer_replication/run_model4.py
SOURCES = {"model 6 (Barra industries)": BOYER, "model 4 (no industries)": M4}
BACKTESTS = {"daily refit": BT["T60_price5_russell"], "monthly pooled": BT["T60_monthly_pooled"],
             "FF3 model 4 (CRSP)": BT["ff3_model4"]}


def span(src, quintiles=False):   # actual formation months in a results folder
    f, col = (src / "monthly_quintile_returns.csv", "return_month") if quintiles else (src / "monthly_return_coefficients.csv", "month")
    if not f.exists():
        return ""
    m = pl.read_csv(f, try_parse_dates=True)[col].unique().sort()
    if quintiles:
        m = m.dt.offset_by("-1mo")   # portfolios formed the month before the return month
    return f"formation months {m.min():%b %Y} - {m.max():%b %Y} ({m.len()} months)"


def ready(*paths):
    missing = [str(p) for p in paths if not Path(p).exists()]
    if missing:
        display(Markdown("**Not ready yet:** " + ", ".join(f"`{m}`" for m in missing)))
    return not missing


status = [(name, path) for name, path in [
    ("Boyer: Table 2 regressions", BOYER / "summary_barra_common_sectors.csv"),
    ("Boyer: correlation with predskew", BOYER / "predskew_comparison_summary.csv"),
    ("Boyer: return regressions (Table 7)", BOYER / "return_regression_summary.csv"),
    ("Boyer: quintile sorts (Table 3)", BOYER / "quintile_backtest_summary.csv"),
    ("FF3 model 4: regressions + quintiles", M4 / "quintile_backtest_summary.csv"),
    ("FF3 model 4: backtest signal", M4 / "signal_cache/signal_specification.json"),
    ("Daily signal", DAILY_CACHE / "forecast_coverage.json"),
    ("Monthly pooled signal + Fama-MacBeth", POOLED_CACHE / "fama_macbeth_pooled.csv"),
    *[(f"Backtest, {sig}", root / "monthly_long_only/performance_summary.csv") for sig, root in BACKTESTS.items()]]]
display(pl.DataFrame({"output": [s for s, _ in status], "ready": ["yes" if p.exists() else "-" for _, p in status]}))
""")

# ---------------------------------------------------------------- 1. Boyer replication
md("""
## 1. Boyer replication (`boyer_replication/`, job `andy_boyer`)

### 1a. Forecasting regression (paper Table 2, model 6)
Average monthly coefficient of realized skewness on predictors 60 months earlier, 1988-2005. `%sig` = share of months
significant at 5% with the average's sign. Industries are Barra sectors (FF17 needs SIC codes, which sf-quant lacks).
Units of momentum and turnover may differ from the paper's.
""")
code("""
PAPER_T2 = {"is": (0.081, 0.894), "iv": (8.987, 0.770), "mom": (-0.001, 0.631), "turnover": (-0.333, 0.120),
            "nasdaq": (-0.180, 0.571), "small": (0.827, 1.000), "med": (0.387, 0.782)}
if ready(BOYER / "summary_barra_common_sectors.csv"):
    t2 = (pl.read_csv(BOYER / "summary_barra_common_sectors.csv")
          .with_columns(pl.col("term").str.replace("_lag$", "").alias("term"))
          .filter(pl.col("term").is_in(list(PAPER_T2))))
    t2 = t2.with_columns(pl.col("term").replace_strict({k: v[0] for k, v in PAPER_T2.items()}).alias("paper_coef"),
                         pl.col("term").replace_strict({k: v[1] for k, v in PAPER_T2.items()}).alias("paper_%sig"))
    order = {k: i for i, k in enumerate(PAPER_T2)}
    display(t2.sort(pl.col("term").replace_strict(order))
              .select("term", pl.col("mean_coefficient").round(3).alias("ours_coef"), "paper_coef",
                      pl.col("paper_comparable_pctsig").round(3).alias("ours_%sig"), "paper_%sig",
                      "months", pl.col("mean_n").round(0), pl.col("mean_adj_r2").round(3)))
    print("paper: 3,244 stocks/month, adj. R2 0.152")
""")

md("""
#### Model 4: same regression without industry dummies (CRSP + FF3 only), with an intercept
Used for the 1995-2019 signal. Shown for the paper's window and for 1995-2019. Paper values above are model 6.
""")
code("""
if ready(M4 / "summary_model4.csv"):
    t4 = pl.read_csv(M4 / "summary_model4.csv").with_columns(pl.col("term").str.replace("_lag$", ""))
    order = {k: i for i, k in enumerate(["intercept", *PAPER_T2])}
    display(t4.with_columns(pl.col("mean_coefficient").round(3).cast(pl.String) + " ("
                            + pl.col("paper_comparable_pctsig").round(2).cast(pl.String) + ")")
              .pivot(on="window", index="term", values="mean_coefficient")
              .sort(pl.col("term").replace_strict(order, default=99)))
    print("cells: mean coefficient (%sig)")
    display(t4.group_by("window").agg(pl.col("months").first(), pl.col("mean_n").first().round(0),
                                      pl.col("mean_adj_r2").first().round(3)).sort("window"))
""")

md("""
### 1b. How close is the forecast to Boyer's own? (target: correlation about 0.7)
Same stock (PERMNO) and formation month in both files.
""")
code("""
if ready(BOYER / "predskew_comparison_summary.csv"):
    display(pl.read_csv(BOYER / "predskew_comparison_summary.csv"))
from results_tables import predskew_by_month
m = pl.read_parquet(BOYER / "predskew_comparison_matches.parquet") if (BOYER / "predskew_comparison_matches.parquet").exists() else None
by = predskew_by_month(m) if m is not None else (pl.read_csv(BOYER / "predskew_monthly_corr.csv", try_parse_dates=True)
                                                 if (BOYER / "predskew_monthly_corr.csv").exists() else None)
if by is not None:
    print(f"average monthly cross-sectional correlation: Pearson {by['pearson'].mean():.3f}, "
          f"Spearman {by['spearman'].mean():.3f} over {by.height} months")
    fig, ax = plt.subplots(1, 2 if m is not None else 1, figsize=(13 if m is not None else 7, 4), squeeze=False)
    ax = ax[0]
    ax[0].plot(by["month"], by["pearson"], label="Pearson"); ax[0].plot(by["month"], by["spearman"], label="Spearman")
    ax[0].axhline(0.7, color="red", ls="--", lw=1, label="target 0.7"); ax[0].set_ylim(0, 1)
    ax[0].set_title("Monthly correlation with Boyer's forecast"); ax[0].legend()
if m is not None:   # stock-level scatter: live results only (not in the committed snapshot)
    s = m.sample(min(m.height, 20_000), seed=0)
    ax[1].scatter(s["posted_expected_is"], s["local_expected_is"], s=2, alpha=0.3)
    lim = [min(s["posted_expected_is"].min(), s["local_expected_is"].min()), max(s["posted_expected_is"].max(), s["local_expected_is"].max())]
    ax[1].plot(lim, lim, color="red", lw=1); ax[1].set_xlabel("Boyer E[is]"); ax[1].set_ylabel("ours E[is]")
    ax[1].set_title("Stock-months (sample of 20,000)")
if by is not None:
    plt.tight_layout(); plt.show()
""")

md("""
### 1c. Does expected skewness predict next-month returns? (paper Table 7)
Monthly cross-sectional regressions of next-month return (%) on E[is] and controls; mean coefficient with Newey-West t.
Paper, individual stocks, full controls: **-0.297 (t -1.77)**. Model 6 here uses every estimable month from July 2000
(its first possible forecast: Barra industries start mid-1995, lagged 60 months) through 2019.
""")
code("""
M6X = BOYER / "model6_2000_2019"   # run_model6_2000_2019.py: model 6 over every estimable month 2000-07..2019-11
SOURCES_1C = {"model 6 (Barra industries)": M6X if (M6X / "return_regression_summary.csv").exists() else BOYER,
              "model 4 (no industries)": M4}
for label, src in SOURCES_1C.items():
    display(Markdown(f"**{label}**, {span(src)}"))
    if not ready(src / "return_regression_summary.csv"):
        continue
    rr = pl.read_csv(src / "return_regression_summary.csv")
    cell = (pl.col("mean_coefficient").round(3).cast(pl.String) + " (" + pl.col("nw_t_stat").round(2).cast(pl.String) + ")")
    models = ["eis_only", "eis_iv1m", "eis_iv1m_size", "available_controls"]
    display(rr.with_columns(cell.alias("coef (NW t)"))
              .pivot(on="model", index="term", values="coef (NW t)")
              .select("term", *[c for c in models if c in rr["model"].unique().to_list()]))
    display(rr.group_by("model").agg(pl.col("months").first(), pl.col("mean_n").first().round(0),
                                     pl.col("mean_adj_r2").first().round(4)).sort("model"))
""")

md("""
#### Same regressions, next-month return in excess of the market
Dependent variable: stock return minus the market return (Fama-French `mkt_rf + rf`, compounded to the month), in %.
The market return is the same for every stock in a month, so only the **intercept** changes; every slope and its
t-stat is identical to the table above. (To change the slopes, subtract beta x market instead.)
""")
code("""
from results_tables import market_excess

for label, src in SOURCES_1C.items():
    display(Markdown(f"**{label}**, {span(src)}"))
    if (src / "expected_skew_next_month_returns.parquet").exists():
        display(market_excess(src / "expected_skew_next_month_returns.parquet"))
    elif ready(src / "market_excess_summary.csv"):
        display(pl.read_csv(src / "market_excess_summary.csv"))
""")

md("""
### 1d. Quintile portfolios sorted on E[is] (paper Table 3)
Monthly returns over t+1, equal- and value-weighted. Q1 = lowest expected skewness. Paper (VW, 1988-2005):
Q1-Q5 **0.67%/month (t 2.91)**.
""")
code("""
PAPER_VW = [1.189, 1.115, 1.105, 1.059, 0.515]
for label, src in SOURCES.items():
  display(Markdown(f"**{label}**, {span(src, quintiles=True)}"))
  if ready(src / "quintile_backtest_summary.csv"):
    q = pl.read_csv(src / "quintile_backtest_summary.csv").filter(pl.col("frequency") == "monthly")
    display(q.with_columns((100 * pl.col("mean_return")).round(3).alias("mean_%/month"), pl.col("nw_t_stat_mean").round(2))
             .pivot(on="weighting", index="portfolio", values=["mean_%/month", "nw_t_stat_mean"]))
    fig, ax = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
    for a, w in zip(ax, ["equal_weight", "value_weight"]):
        g = q.filter((pl.col("weighting") == w) & pl.col("portfolio").str.starts_with("Q") & ~pl.col("portfolio").str.contains("-"))
        a.bar(g["portfolio"], 100 * g["mean_return"], color="steelblue", label="ours")
        if w == "value_weight":
            a.plot(["Q1", "Q2", "Q3", "Q4", "Q5"], PAPER_VW, "ko--", label="paper")
        a.set_title(f"{w.replace('_', ' ')}: mean return by quintile (%/month)"); a.legend()
    plt.tight_layout(); plt.show()
  cum = BOYER / "model6_2000_2019" if src == BOYER and (BOYER / "model6_2000_2019/monthly_quintile_returns.csv").exists() else src
  if (cum / "monthly_quintile_returns.csv").exists():   # model 6 chart: 2000-2019 run (run_model6_2000_2019.py)
    mq = pl.read_csv(cum / "monthly_quintile_returns.csv", try_parse_dates=True)
    fig, ax = plt.subplots(figsize=(11, 4))
    for col, wlabel in [("ew_return", "equal-weighted"), ("vw_return", "value-weighted")]:
        w = mq.pivot(on="quintile", index="return_month", values=col).sort("return_month").drop_nulls(["1", "5"])
        ax.plot(w["return_month"], 100 * ((1 + w["1"] - w["5"]).cum_prod() - 1), label=wlabel)
    ax.axhline(0, color="gray", lw=0.6); ax.set_title(f"{label}, {span(cum, quintiles=True)}:\\ncumulative Q1-Q5 return (%), low minus high E[is]")
    ax.legend(); plt.show()
""")

# ---------------------------------------------------------------- 2. regressions
md("""
## 2. Expected-skewness regressions: daily refits vs monthly pooled Fama-MacBeth

**Daily refit** (Andy's default): one regression per trading day. **Monthly pooled**: one regression per month
stacking every stock-day of the month; month m's coefficients forecast month m+1. Fama-MacBeth treats each monthly
coefficient as one observation. The 60-month targets overlap, so these t-stats overstate significance.
""")
code("""
REG = ["is", "iv", "mom", "small", "medium"]
daily_files = sorted(DAILY_CACHE.glob("forecast_fits_*.csv"))
daily = pl.concat([pl.read_csv(f, try_parse_dates=True) for f in daily_files]) if daily_files else None
pooled = pl.read_csv(POOLED_CACHE / "pooled_monthly_coefficients.csv", try_parse_dates=True) \\
    if (POOLED_CACHE / "pooled_monthly_coefficients.csv").exists() else None

rows = []
if daily is not None:   # same statistics for the daily fits (each day one observation) for comparison
    for r in REG:
        b = daily[f"b_{r}"].drop_nulls().to_numpy()
        rows.append({"regressor": r, "daily: mean": b.mean(), "daily: t (days as obs)": b.mean() / (b.std(ddof=1) / np.sqrt(len(b)))})
if ready(POOLED_CACHE / "fama_macbeth_pooled.csv"):
    fm = pl.read_csv(POOLED_CACHE / "fama_macbeth_pooled.csv")
    display(fm.with_columns(pl.selectors.float().round(4)))
    if rows:
        display(pl.DataFrame(rows).join(fm.select("regressor", pl.col("mean").alias("pooled: mean"),
                                                   pl.col("t_stat").alias("pooled: FM t")), on="regressor")
                  .with_columns(pl.selectors.float().round(4)))
""")
code("""
if daily is not None or pooled is not None:
    fig, axes = plt.subplots(1, len(REG), figsize=(18, 3.4))
    for ax, r in zip(axes, REG):
        if daily is not None:
            ax.plot(daily["date"], daily[f"b_{r}"], lw=0.5, alpha=0.5, label="daily refit")
        if pooled is not None:
            ax.plot(pooled["month"], pooled[f"b_{r}"], "o-", ms=2, color="tab:red", label="monthly pooled")
        ax.axhline(0, color="gray", lw=0.6); ax.set_title(r)
    axes[0].legend(); fig.suptitle("Forecasting-regression coefficients over time"); plt.tight_layout(); plt.show()
""")

# ---------------------------------------------------------------- 3. backtests
md("""
## 3. Fund backtests (sf-quant optimizer, 5% tracking-error target, beta-neutral, gross)

`active` = long-short active book, `long_only` = fund mandate (total weights >= 0). Rebalanced daily, weekly or
monthly from the same daily optimizations. **FF3 model 4 (CRSP)** is monthly only and starts July 1995 (the other
two start 2010). Statistics are recomputed here from the return files at the right frequency: Andy's weekly/monthly
`performance_summary.csv` annualizes with 252 periods, which overstates their IR (about 4.6x for monthly).
""")
code("""
FREQS, BOOKS = ["daily", "weekly", "monthly"], ["active", "long_only"]
perf, curves, checks = [], {}, []
for sig, root in BACKTESTS.items():
    for f in FREQS:
        for b in BOOKS:
            d = root / f"{f}_{b}"
            if not (d / "performance_summary.csv").exists():
                continue
            r = pl.read_parquet(d / "daily_returns.parquet") if (d / "daily_returns.parquet").exists() \\
                else pl.read_csv(d / "daily_returns.csv", try_parse_dates=True)
            w = r.pivot(on="portfolio", index="date", values="return").sort("date")
            curves[(sig, f, b)] = w
            a = w["active"]
            ppy = {"daily": 252, "weekly": 52, "monthly": 12}[f]
            perf.append({"signal": sig, "rebalance": f, "book": b, "start": w["date"].min(), "end": w["date"].max(),
                         "active return %/yr": 100 * a.mean() * ppy, "TE %/yr": 100 * a.std() * ppy ** .5,
                         "IR": a.mean() / a.std() * ppy ** .5, "t-stat": a.mean() / a.std() * a.len() ** .5,
                         "fund return %/yr": 100 * w["total"].mean() * ppy, "benchmark %/yr": 100 * w["benchmark"].mean() * ppy})
            if (d / "optimizer_checks.csv").exists():
                c = pl.read_csv(d / "optimizer_checks.csv")
                checks.append({"signal": sig, "rebalance": f, "book": b,
                               "max |sum h|": c["sum_active_weight"].abs().max(), "max |beta h|": c["active_beta"].abs().max(),
                               "max ex-ante TE": c["annualized_ex_ante_te"].max(), "min total weight": c["min_total_weight"].min()})
if not perf:
    display(Markdown("**Not ready yet:** no `performance_summary.csv` in the backtest folders."))
else:
    display(pl.DataFrame(perf).with_columns(pl.selectors.float().round(3)))
    print("Post-optimization checks (manual: sum h ~ 0, beta'h ~ 0, TE <= 5%, long-only min weight >= 0):")
    display(pl.DataFrame(checks).with_columns(pl.selectors.float().round(5)))
""")
code("""
if curves:
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.5), sharey=True)
    for ax, b in zip(axes, BOOKS):
        for (sig, f, bk), w in curves.items():
            if bk == b:
                ax.plot(w["date"], 100 * ((1 + w["active"]).cum_prod() - 1),
                        ls={"daily refit": "-", "monthly pooled": "--"}.get(sig, "-"), lw=2 if "FF3" in sig else 1.2,
                        label=f"{sig}, {f}")
        ax.axhline(0, color="gray", lw=0.6); ax.set_title(f"{b}: cumulative active return (%)"); ax.legend(fontsize=8)
    plt.tight_layout(); plt.show()

    fig, axes = plt.subplots(1, 3, figsize=(20, 4.5))
    for ax, sig in zip(axes, BACKTESTS):
        w = curves.get((sig, "monthly", "long_only"))
        if w is None:
            continue
        for col, label in [("total", "fund"), ("benchmark", "benchmark")]:
            ax.plot(w["date"], 100 * ((1 + w[col]).cum_prod() - 1), label=label)
        ax.set_title(f"{sig}, monthly long-only:\\nfund vs benchmark, cumulative return (%)"); ax.legend()
    plt.tight_layout(); plt.show()
""")

nb = {"cells": CELLS, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
Path(__file__).with_name("results_overview_v4.ipynb").write_text(json.dumps(nb, indent=1))
print("wrote results_overview_v4.ipynb")
