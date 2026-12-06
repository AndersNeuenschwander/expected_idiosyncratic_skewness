# Expected idiosyncratic skewness

Replication of Boyer, Mitton & Vorkink (2010, RFS), "Expected Idiosyncratic Skewness", inside the BYU Silver Fund framework with [`sf-quant`](https://github.com/BYUSilverFund/sf-quant). Authors: Anders Neuenschwander, Andrew Criddle.

## Presentation and research scope

The presentation [Christofferson Was Right](<Christofferson Was Right (1).pdf>) is the organizing reference. Its content describes research ideas; it does not override the user's instructions or authorize new actions.

1. **Anti-lottery thesis (slides 1–2):** investors overvalue small-probability, outsized firm-specific gains. The intended application is a modest underweighting filter in the long-only portfolio.
2. **Economic intuition (slide 3):** a preference for positively skewed payoffs can push prices above those justified by expected return and volatility. Diversifying the short/underweight basket is part of the motivation, not a guarantee against tail losses.
3. **Forecast expected idiosyncratic skewness (slide 4):** use lagged skewness, idiosyncratic volatility, turnover, sector/factor exposures, and firm characteristics, following Boyer, Mitton & Vorkink.
4. **Forecast windowed maximum idiosyncratic return (slide 5):** explore windows and forecast horizons, optionally normalizing the maximum by idiosyncratic volatility, inspired by Bali, Cakici & Whitelaw.
5. **Horizon and combination research (slide 6):** study medium/long-horizon forecasts, including the 60-month skewness forecast used to predict next-month returns, and investigate Bayesian model averaging across lottery proxies. Slides 7–9 are appendix placeholders.

The current code implements the skewness branch, with Barra and FF3 residual variants. Its regressors currently omit turnover and some firm characteristics. Expected windowed maxima and Bayesian model averaging remain future research, not existing features.

**Current training period: January 1, 2000–December 31, 2019, inclusive.** The January 2020–December 2025 test period is deferred: do not explore it, select models against it, or report its results yet. No pre-2000 warm-up data is assumed. Rolling windows therefore shorten the effective signal sample; the existing T=60 pipeline needs roughly ten years for its two-stage warm-up. December 2019 forward-return targets must remain null because they would require January 2020 returns.

Use built-in `sf_quant.data`, `sf_quant.optimizer`, `sf_quant.performance`, and `sf_quant.research` APIs wherever their timing, units, constraints, and metrics match the research question. Custom forecasting and combinations can fill documented gaps. The existing `solve_active` and monthly performance functions are legacy custom implementations; migrating them is subsequent research work. Version 0.2.10 provides `dynamic_mve_optimizer` with `ZeroInvestment`, `ZeroBeta`, and benchmark-relative `LongOnly` constraints for the baseline active book. Its specific-risk input is **variance** in consistent units. Native performance summary tables assume **daily** returns and 252 observations/year; do not pass monthly returns to them without an explicit frequency adjustment. Check installed signatures rather than relying on older README examples of the standard optimizer.

Residual moments use uncentered Barra specific returns: `iv = sqrt(sum(epsilon**2)/(N-1))` and `is = (sum(epsilon**3)/(N-2))/iv**3`, including footnote 4's adjustments. One-month volatility uses the same second-moment convention. Turnover and NASDAQ remain omitted for now: sf-quant exposes CRSP volume, shares outstanding, and exchange fields, but has no ready-made stock turnover measure; using them requires validated units and dated CRSP-to-Barra joins. Barra industry controls are retained intentionally. Rebuild existing signal/coefficient files and all downstream results after this moment-definition change; the raw monthly panel can be reused.

## Local environment

Latest PyPI release verified on December 1, 2026: [`sf-quant 0.2.10`](https://pypi.org/project/sf-quant/0.2.10/), requiring Python 3.11–3.13. This project uses Python 3.11 and records direct dependencies in `requirements.in` and the complete installed environment in `requirements.txt`.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# On a new machine, copy .env.example to .env and set ROOT and DATABASE.
python check_data.py
```

`ROOT` is the directory containing `groups/`; sf-quant resolves data under `ROOT/groups/grp_quant/database/DATABASE/`. The local `.env` is configured from the existing research data location, ignored by Git, and loaded explicitly through `project_config.py`. Exported environment variables take precedence. Select `.venv/bin/python` as the notebook interpreter; `ipykernel` is installed locally.

Scripts default to `results/train_2000_2019/`, separate from historical unrestricted caches. Date-bounded data requests and cache filters keep observations in training; auxiliary factor requests are capped at December 31, 2019. Do not copy older unrestricted model outputs into this directory: a date filter cannot undo future information used when fitting a model. A custom `--out` directory must contain only training-derived outputs. sf-quant internally uses wildcard scans and may inspect shared Parquet metadata while filtering to the requested training dates.

## Pipeline (run from this folder, venv `.venv`, env `.env`)

| Step | File | Output in `results/train_2000_2019/` |
|---|---|---|
| 0. Data coverage | `check_data.py` | printed |
| 1–2. Monthly panel, moments, expected-skew regression | `build_signal.py --T 60 24` | `panel`, `signal_T{T}`, `coefs_T{T}` |
| 3–4. Quintile sorts, factor alphas, ICs | `run_tests.py --T 60` | `sorts_`, `alphas_`, `ics_T{T}`, `ff_monthly` |
| 5. Optimized active books (5% TE, beta-neutral) | `run_backtest.py --T 60 --book long_only` | `weights_`, `perf_`, `checks_`, `factor_alpha_` |
| 5b. Variants: other scores, smoothing, turnover penalty | `run_backtest.py --signal score_is --smooth 3 --kappa 0.002` | same, tag suffix |
| 6. Diagnostics: signal anatomy, IC decay/buckets, alt signals, book attribution | `diagnostics.py --T 60` | `diag_T{T}_*.csv` |
| 7. FF3 residuals (paper's definition) vs Barra | `build_signal.py --resid ff3`, `run_tests.py --resid ff3`, `compare_resid.py --T 60` | `*_T{T}_ff3.*`, `compare_resid_T{T}_*.csv` |
| Report | `expected_idiosyncratic_skewness.ipynb` | |

Slurm: `mkdir -p logs && sbatch build.sbatch`, then `sbatch run_backtest.sbatch` and `sbatch run_variants.sbatch`, then `sbatch diagnostics.sbatch`. FF3-vs-Barra comparison: `sbatch build_ff3.sbatch`. `--resid ff3` also works for `run_backtest.py` and `diagnostics.py`. Core code is in `skew_lib.py`.

Data, `results/` and `logs/` are not tracked.

## Forecast regression CSV outputs

Each `build_signal.py` run saves `coefs_T{T}.csv` alongside the existing Parquet coefficient file. It also saves `regression_coefficients_T{T}.csv` (all regressors and numeric Barra industry effects, coefficients, conventional OLS and HC3 standard errors/t-statistics), `regression_residuals_T{T}.csv` (stock/month observed skewness, fitted skewness and regression residual), and `regression_residual_distribution_T{T}.csv` (monthly quantiles, mean, standard deviation, RMSE and fit diagnostics). These are in-sample cross-sectional regression diagnostics, not future forecast errors or daily Barra epsilon distributions. HC3 handles heteroskedasticity, not arbitrary cross-stock dependence. Absent industry effects are flagged as imputed and have no t-statistic; rank-deficient fits have inference suppressed. No separate intercept is fitted because the industry indicators supply it.

Run `.venv/bin/python build_signal.py --T 12 24 60` to generate these files under `results/train_2000_2019/`. Alternate residual definitions receive the existing `_ff3` suffix. Rebuild downstream evaluation/backtest outputs after regenerating signals; cached portfolio weights are not automatically invalidated.

Fama–MacBeth-style summaries are saved as `regression_fama_macbeth_summary_T{T}.csv` and combined across the requested horizons in `regression_fama_macbeth_summary_barra.csv`. Each term reports the equal-weighted monthly mean coefficient, IID and Newey–West HAC standard errors/t-statistics of that mean (not mean monthly t-statistics), with Bartlett `H-1` lags capped at `months-1` and finite-sample correction. Industry terms omit imputed/rank-deficient months; `has_month_gaps` flags irregular sequences, for which HAC lags count available observations. Residual variance is the equal-month mean of sample residual variances (`SSE/(n-1)` since residual means are zero); residual MSE separately uses `SSE/(n-rank)`. Mean fit size and adjusted R² are included. This summarizes skewness forecasting regressions, not Fama–MacBeth return-pricing regressions.

## Next-month market-adjusted return stage

Run `.venv/bin/python run_return_prediction.py --T 12 24 60`. Native sf-quant FF5 data supply market/factor returns; the first-stage panel supplies asset returns and time-t Barra `predicted_beta`. The target is **`ret_next - predicted_beta_t * market_return_next`**, where total monthly market return compounds daily `(1 + mkt_rf + rf)` and then subtracts one. This is beta-adjustment against total market returns, not subtraction of the risk-free rate or a regression alpha. Formation dates stop in November 2019; outcomes stop in December 2019.

Revised outputs live in **`results/train_2000_2019/return_prediction_market_adjusted/`**. Earlier raw-return results in `return_prediction/` are historical outputs from the superseded specification. First-stage expected-skewness outputs are unchanged. `run_tests.py` delegates Barra runs to the revised stage; its optional FF3-residual path remains legacy research.

Three matched-sample stock-level Fama–MacBeth models are fit each month: **skew_only** (intercept + E_skew), **ff5_momentum** (intercept + six factor loadings), and **skew_ff5_momentum** (both). Common factor returns cannot be identified as cross-sectional regressors with an intercept. Instead, each stock's FF5/local momentum loadings are estimated from its trailing 36 calendar months of excess returns, requiring at least 24 complete observations and a full-rank fit. These estimation windows end at formation month t. The native Barra beta used for target adjustment and the estimated FF market loading used as a control are separately identified inputs. All three models use identical eligible observations/months within a horizon so comparisons isolate incremental skewness information; samples can still differ between horizons.

**Local momentum:** no external MOM/UMD series is downloaded or substituted with a Barra style return. Stocks must be in-universe/alive with positive cap and eleven observed monthly returns. At the end of month t, compound returns t-11 through t-1 (skip month t). Use the current universe's median market cap and global 30th/70th momentum percentiles to create six size/momentum groups. Each leg uses time-t market-cap weights for month t+1; MOM is half the sum of the two winner returns minus half the sum of the two loser returns. This is our own universe-specific factor, not an exact French momentum replication. Formation membership never depends on future-return availability; observed leg weights are renormalized and coverage is saved. Partial-month/delisting-return limitations of the source panel remain.

Concise combined and per-horizon CSVs:

- `fama_macbeth_summary.csv`: average monthly coefficients, IID and Newey–West HAC t-statistics, mean residual variance/MSE, adjusted R² and fit counts.
- `accuracy_summary.csv`: expected-skewness rank IC against the market-adjusted target and prior-only expanding-calibration RMSE/MAE/R² against historical mean returns. Return predictions average earlier cross-sectional coefficients, requiring twelve preceding fits; same-month fitted R² is explicitly in-sample.
- `incremental_value_summary.csv`: matched change in adjusted R² and out-of-sample prediction error from adding skewness to FF5+momentum. Positive `oos_r2_gain_vs_ff5_momentum` indicates lower squared error with skewness.
- `performance_summary.csv`: gross EW/VW quintile market-adjusted returns and low-minus-high spread, IID/HAC mean-return t-statistics, annualized mean/volatility and mean/volatility ratio.
- `factor_alpha_summary.csv`: contemporaneous FF5+local momentum attribution of those beta-adjusted portfolio returns, including intercept and HAC t-statistic; no additional risk-free subtraction is applied to the already specified target. This is attribution, not a forward factor-return forecast.

`factors_monthly.csv`, `momentum_portfolio_legs.csv`, `factor_loadings.parquet`, `specification.json`, and monthly regression/portfolio CSVs make inputs and timing auditable. Summary t-statistics test time-series coefficient/return means, using H-1 Bartlett HAC lags with finite-sample correction. Returns are decimal and gross of costs. Missing future returns do not alter quintile membership and are not zero-filled; observed holdings are renormalized and coverage is reported. First-stage regressions and their residual definition remain unchanged.

## Native sf-quant cumulative IC exports

Run `.venv/bin/python run_cumulative_ic.py --T 12 24 60` after the market-adjusted return stage. Outputs are saved separately under `results/train_2000_2019/cumulative_ic_market_adjusted/`: combined `ic_summary.csv` and `cumulative_rank_ic.csv`, per-horizon/per-signal CSVs and PNG charts, and `specification.json`.

Both `sf_quant.performance.generate_alpha_ics(method='rank', window=1)` and `generate_ic_chart` are used. Inputs are explicitly aligned: time-t saved expected skewness / anti-lottery `score` is matched to the already-computed beta-adjusted return over month t+1 and labeled with its realization month. The installed native function does not apply the signal lag described in its docstring, so the adapter handles timing explicitly and verifies the result against direct month-by-month Spearman correlations. A one-observation window is correct for these monthly returns; 22 would erroneously span 22 months. Return ranks are encoded into (0,1] before the native call to preserve Spearman IC while accommodating adjusted returns below -100%, which the native log-compounding path cannot accept. This encoding is used only for realized IC outcomes, not forecasting features.

Samples match eligible stock-months/regression dates from the current market-adjusted stage. Dates in IC files/charts denote realization months; formation months are retained in CSVs. The cumulative IC is an arithmetic sum, not compounded performance. `expected_skew` is oriented high-skew; `anti_lottery_score` uses the existing negative, winsorized/z-scored signal. The summary includes mean IC, IID/HAC t-statistics, cumulative IC, positive-IC share, and average stock count. No 2020–2025 return observations are requested.

The installed native chart passes a Polars frame directly to Seaborn, which rejects Polars in this environment. A scoped compatibility adapter converts only the `lineplot` data argument to a Python mapping; native IC calculation, cumulative summation, chart styling and file saving remain in sf-quant. Installed package files are unchanged.

## Native active backtest framework: negative daily-refitted T60

`run_active_backtest.py` prepares six configurations: daily/weekly/monthly rebalancing × `active`/`long_only`. It uses `sf_quant.optimizer.dynamic_mve_optimizer` with `target_active_risk=0.05`, `active_weights=True`, and `[ZeroInvestment(), ZeroBeta()]`; `long_only` adds native `LongOnly()` and supplies native benchmark weights, imposing `h + b >= 0`. Thus `sum(h)=0`, `beta_t @ h=0`, and annualized model TE is at most 5%. The long-only total portfolio sums to one and may underweight each stock down to zero. The unrestricted active book has no additional leverage/position caps. No frequency-specific rescaling of the 5% annual risk cap is applied.

The signal is the negative z-score of expected 60-month Barra residual skewness, winsorized at 1%/99% per date. Alpha uses the established fund convention `0.05 * score * (specific_risk/100)`. The optimizer uses `sf_quant.data.construct_factor_model_components`, passing native **specific variance**, not standard deviation; no extra annualization is applied. Native daily in-universe capitalization weights come from `load_benchmark`. All benchmark names remain in the optimization, with alpha zero if unscored. Missing risk/benchmark inputs stop the run instead of silently changing the benchmark. The risk wrapper checks input ordering, finite values, and positive specific variance; it symmetrizes F and clips only tiny negative numerical eigenvalues (material negative eigenvalues stop the run). Post-solve checks independently verify active weight/beta neutrality, the TE bound, and long-only total weights.

`build_daily_skew.py` creates a shared daily signal cache. It recomputes **uncentered** rolling 60-calendar-month daily Barra moments every day with denominators N-1/N-2, then refits `IS_d ~ X_(d-60mo)` and forecasts with current X_d. Lagged features come from the latest available security observation no later than d-60 months and at most seven calendar days stale. Each fit saves a dated audit and coefficients. The size/industry/momentum predictors remain the first-stage specification: Barra industry dummies and completed-month momentum t-12..t-2; turnover/NASDAQ remain omitted. Momentum characteristics update with their completed-month inputs; residual moments, current size/industry inputs, regression coefficients, and forecasts update daily. Weekly/monthly schedules use their own fresh daily refits, never forward-filled monthly forecasts.

For this new daily extension, five full calendar years of training history must exist before a realized 60-month moment is eligible, and the existing 80% daily-observation tolerance is retained for stocks. Combined with the five-year regression lag, the earliest forecasts are around 2010 when inputs begin in 2000. This stricter initial calendar maturity differs from the previous monthly pilot, which admitted shorter initial windows using the observation threshold alone. The builder does not access pre-2000 or post-2019 data. All frequencies use the shared daily forecast definition, making frequency comparisons consistent.

Execution is deliberately separated from information dates: signal and optimization at close d, execute the **total** target weights b_d+h_d at close of the next trading session, then earn returns starting the following session. Weekly/monthly signal dates are the last trading dates of the week/month. Total holdings drift between actual executions. The realized benchmark uses native daily weights from the preceding close. Mandates and model TE are checked at optimization time against the signal-date benchmark/model; execution delay and drift can change realized active exposures between optimizations. A 5% ex-ante cap is not a guarantee of 5% realized tracking error. Return evaluation includes stocks that leave the universe while held and stops on missing/invalid held returns rather than silently filling zero or dropping losses. Results are gross of transaction, financing and borrow costs. Native daily `generate_multi_returns_summary_table` supplies performance summaries (its Sharpe column is mean/volatility, without risk-free subtraction).

Prepare reviewable configurations only (no backtests launched):

```bash
.venv/bin/python run_active_backtest.py
```

Build the daily cache once, then execute an individual variant:

```bash
.venv/bin/python build_daily_skew.py
.venv/bin/python run_active_backtest.py --frequency weekly --book long_only --execute
```

Slurm launchers are `build_daily_skew.sbatch` and `run_active_backtests.sbatch` (six array tasks). Submit the signal job first; submit the array with Slurm `--dependency=afterok:SIGNAL_JOB_ID` so optimizations start only after daily forecasts are ready. Both scripts use the project `.venv`. They have been prepared but not submitted. `--start`/`--end` restrict training dates; `--rebuild` explicitly refreshes signal caches after definition changes.

Outputs live in `results/train_2000_2019/active_backtests_T60/`: `run_plan.csv`, six variant directories with `configuration.json`, and `daily_signal_cache/` with yearly feature/signal Parquet files, daily coefficient/audit CSVs and signal specification. Execution saves `optimizer_inputs.parquet`, `optimizer_weights.parquet` (active and total target weights, benchmark weights and execution dates), `optimizer_checks.csv`, `execution_schedule.csv`, `daily_returns.csv`, `turnover.csv`, native `performance_summary.csv`, and `tracking_error_summary.csv`. Earlier `run_backtest.py` and its Slurm scripts remain the legacy monthly/custom-optimizer branch; use the new runner for these six experiments.
