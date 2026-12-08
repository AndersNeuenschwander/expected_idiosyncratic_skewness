# Python Reproduction Brief: Predicted Stock Skewness Pipeline

## Purpose and source of truth

Reimplement the empirical pipeline in Python in the related project, preserving the SAS methodology closely enough to reproduce its intermediate data and portfolio tables. The supplied SAS archive is the specification; do not silently modernize choices such as sample screens, return alignment, weighting, or standard errors. Record any deliberate deviations and quantify their effect.

The primary top-level source files are `getskew0.sas`, `getskew.sas`, `xreg.sas`, `xreg2.sas`, and `ap2.sas`. `README` describes the intended sequence. The `hskew/` directory contains earlier versions, checks, and alternative analyses; consult it to resolve a question only when the top-level implementation is incomplete, and document which version was followed.

**Important limitation:** the archive does not contain the CRSP daily/monthly databases or SAS datasets, and it does not appear to contain authoritative final result tables or SAS logs. It includes Fama–French text files, a date-to-month index, two Excel workbooks, and old logs. Exact numeric replication is therefore conditional on obtaining the same licensed inputs and identifying the source/version of the reference tables. Treat the Excel files as spot-check references, not automatically as ground truth.

## Pipeline at a glance

1. Build a daily common-stock panel and merge daily Fama–French factors.
2. For each stock and month, estimate trailing 60-calendar-month total and idiosyncratic return skewness and volatility.
3. Build monthly stock characteristics: size groups, industry groups, momentum, and turnover.
4. Join each month’s characteristics to the stock’s realized skewness 60 months later; fit cross-sectional OLS models by month.
5. At month `T`, apply coefficients estimated 60 months earlier to characteristics at `T`. Those training labels mature at `T`. The fitted signal predicts skewness at `T+60`.
6. Rank stocks by predicted idiosyncratic skewness, evaluate next-month value-weighted returns, and estimate portfolio alphas.

Keep the two horizons distinct: the modeled outcome is skewness 60 months ahead; the portfolio test uses the return in the month after the signal date.

## Data and conventions

### Required inputs

- CRSP daily stock file (SAS references `dsf`) and historical stock names (`stocknames`).
- CRSP monthly stock file (`msf`) and historical stock names.
- Daily and monthly Fama–French factor files, with columns corresponding to date, `mkt`, `smb`, `hml`, and `rf`.
- The `crsp_dt.txt` mapping from `yyyymm` to `nm` (or reproduce the same mapping).

The SAS source expects data under machine-specific paths such as `~/crsp`, `~/hskew/`, and `/data1/crspdata`. Replace these with explicit project configuration. The top-level `ap2.sas` expects `~/hskew/FFm.txt`; the archive has a root `FFm.txt`, so map/configure that input rather than assuming the historical path exists.

### Date index

Use the SAS monthly index exactly:

`nm = (year(date) - 1926) * 12 + month(date)`

Thus `nm=565` is January 1973, `nm=1116` is December 2018, and `nm=1176` is December 2023. Use calendar months, not a count of observed stock months, for horizon joins.

### Daily stock panel and skewness

From CRSP daily data, join historical names on `permno` with `namedt <= date <= nameenddt`. Apply the source screens:

- Keep dates from 1951 onward.
- Keep share codes 10 and 11.
- Drop missing returns, returns below -1.0, and zero shares outstanding.
- The SAS multiplies `ret` by 100. Its factor file is read in percent units; `retex = ret - rf`.
- Daily turnover is `vol / (shrout * 1000)`.

Merge factor observations by exact date. The SAS data step checks for missing `hml` and `ret`; `PROC REG` will in practice omit rows missing a model variable. Make missing-data behavior explicit in Python and report how many observations are lost at each step.

For each `(permno, nm=t)`, select daily observations whose month index satisfies `t - 60 < nm <= t` (the current month plus the preceding 59 calendar months). Estimate an OLS regression with an intercept:

`retex ~ mkt + smb + hml`

Store residuals `rysm`. For the same window compute:

- `skew`: skewness of `rysm` (idiosyncratic skewness).
- `vol`: standard deviation of `rysm`.
- `skew_tot`: skewness of raw `ret`.
- `vol_tot`: standard deviation of raw `ret`.
- `_freq_`: usable observation count used by the summary procedure.

The later stage retains rows with `_freq_ >= 250` and nonmissing `skew_tot`. This is a 250-daily-observation threshold, not a requirement for 60 complete months of history. Preserve that rule in the faithful reproduction; separately report how many retained windows have less than 60 months of stock history.

Match SAS `PROC MEANS` skewness and standard-deviation definitions, including missing-value and degrees-of-freedom conventions. Do not assume a library’s default skew estimator is identical. Verify on a small hand-calculated window and on any available workbook observations.

### Monthly characteristics

Join CRSP monthly observations to historical stock names using the same effective-date condition. Keep nonmissing returns, `ret >= -1`, nonzero `shrout`, `shrcd` 10/11, and `nm >= 409` (January 1960). Convert returns to percent (`ret *= 100`). Define:

- `size = abs(prc * shrout)`.
- `nasdaq = 1` when `exchcd == 3`, else 0.
- Each month, rank `size` into three groups. `small=1` for rank 0; `med=1` for rank 1; the largest group is the omitted category.
- Industry indicators come from the explicit SIC range assignments in `xreg.sas`: FF 30 has `i1`–`i29`, FF 17 has `z1`–`z16`, and FF 10 has `j1`–`j9`; the omitted industry is the reference category. Translate those exact ranges rather than substituting a current industry crosswalk. Unknown SICs receive zero indicators, as in the SAS zero-fill logic.

Momentum is computed for signal month `t` using the preceding 11 month indices `t-11` through `t-1`, requiring 11 observations:

`mom_pct = 100 * (product(1 + ret_pct/100) - 1)`

The SAS later converts `mom` from percent to decimal (`mom *= 0.01`). Note that this is the exact source window; do not silently replace it with a textbook 12–2 convention.

Daily turnover is `vol / (shrout * 1000)` for positive `shrout`; aggregate by `permno` and calendar month using the **sum** of daily turnover. The regression-stage sample drops rows with missing or zero `turnover` and missing momentum. Convert volatility from percent to decimal (`vol *= 0.01`); skewness remains dimensionless.

### Forward labels and regression specifications

For each stock/month `t`, attach `skew_f` and `skew_tot_f` from the same `permno` at month `t+60`. The SAS uses a self-join at this offset. The regression sample is restricted to `565 <= t <= 1116`, corresponding to January 1973–December 2018. This allows the forward label to extend through December 2023 (`nm=1176`).

Fit separate cross-sectional OLS regressions by `nm`, with an intercept and complete-case observations. There are eight specifications:

| Target | Model family | Regressors beyond intercept |
|---|---|---|
| `skew_f` | FF 30 / FF 17 / FF 10 / no industry | `skew`, `vo`, `mom`, `turnover`, `nasdaq`, `small`, `med`, plus the corresponding industry dummies |
| `skew_tot_f` | FF 30 / FF 17 / FF 10 / no industry | `skew_tot`, `vo_tot`, `mom`, `turnover`, `nasdaq`, `small`, `med`, plus the corresponding industry dummies |

Here `vo = vol/100` and `vo_tot = vol_tot/100`. The top-level `ap2.sas` combines outputs from model 2 (idiosyncratic, FF 17) and model 6 (total, FF 17); its portfolio sort is on the idiosyncratic prediction (`ipredskew`). Preserve all eight models if reproducing the regression stage, but match model 2/model 6 for the portfolio analysis.

For a prediction signal at month `T`, use the coefficients estimated for `t=T-60` and apply them to the characteristics at `T`. At `T`, the training target for that old cross-section is the skewness realized through `T`; it should be available by the signal formation time. Enforce this timestamp relationship in code and add an assertion that no training label is dated after its coefficient-estimation date. Build the signal after month-end data are available; portfolio returns are joined from `T+1`, not `T`.

## Portfolio tests and reported statistics

`ap2.sas` joins model 2 and model 6 predictions by `(permno, nm)`, drops rows missing either prediction, and sorts the universe each month into five groups using predicted idiosyncratic skewness (`ipredskew`). It joins the return from the next month (`nm_signal = nm_return - 1`) and the size from the signal month. Compute size-weighted mean monthly returns within each quintile. Construct the long–short spread as **lowest predicted-skew quintile minus highest predicted-skew quintile**.

Also compute the unweighted median return in each quintile, then the mean of those monthly medians; the spread is again low minus high. SAS `PROC RANK` tie handling and its group assignment may differ from pandas ranking, so document the chosen equivalent and quantify any discrepancies.

Report monthly means and t-statistics. The plain mean/t-stat output is in `ap2.sas`; Newey–West/HAC intercept tests use SAS `PROC MODEL` with a Bartlett kernel and `kernel=(bart,2,0)` (the source sets `lags=1`). The factor-adjusted analysis aligns monthly factors to the **next-month portfolio return**, subtracts `rf` from quintile returns, and estimates `ret ~ mkt + smb + hml`; the long–short portfolio is treated as already excess return. Reproduce both conventional OLS alpha and the HAC alpha test if possible. Inspect and resolve the SAS parameter declaration in the HAC factor model before treating its results as authoritative: the code declares `b0 b1 b2` but uses `b3` for `hml`.

## Implementation and validation plan

1. **Create a clean Python package/script layout** with configuration for input paths, date bounds, and output directory. Keep transformations as named functions and preserve source variable names in intermediate outputs.
2. **Build daily panel; validate joins and units.** Check uniqueness of `(permno, date)`, historical-name join multiplicity, factor-date coverage, daily return/factor units, and common-share filters.
3. **Compute rolling statistics.** Use calendar-month windows and per-stock daily OLS with intercept. Record observation counts, fit failures, and cases below the 250 threshold.
4. **Build monthly characteristics.** Check one row per `(permno, month)`, size-rank counts, SIC indicator membership, momentum observation counts, and turnover aggregation.
5. **Build forward targets and models.** Create explicit `label_month=t+60`; fit by formation month, persist coefficients/sample sizes/R², and assert training labels are observable at coefficient application time.
6. **Reproduce portfolio tables.** Save monthly stock assignments and quintile/long-short return series before calculating summary statistics.
7. **Compare in order:** daily merged panel summaries; skewness values for one stock/month; monthly characteristic rows; forward-label alignment; coefficients and predictions for selected months; portfolio membership and next-month returns; final means, HAC t-stats, and alphas. Use `d17444.xlsx` and `d17444_me.xlsx` only as targeted spot checks after identifying their columns/date conventions.

Save machine-readable intermediate outputs and a run manifest (input versions, date range, code revision, package versions, and sample counts). Do not claim exact replication until the final portfolio tables agree with a trusted SAS/paper reference within stated tolerances.

## Known source blockers and unresolved choices

- Top-level `getskew.sas` has `llibname` instead of `libname` on line 3; it will not assign the output library as intended.
- Top-level `xreg2.sas` has an active `endsas;` immediately after exporting a one-stock workbook, before the regression/prediction code. The archive as supplied therefore does not execute the full prediction stage. The Python implementation should follow the intended code below that statement, while documenting that those outputs were not generated by this top-level SAS run as written.
- The SAS programs use hard-coded data/library paths and rely on external CRSP datasets. The archive cannot independently recreate the stock panel.
- The top-level code does not specify a single canonical result artifact or automate a comparison against published tables. Request or locate reference outputs before asserting numeric reproduction.
- Confirm exact SAS missing-data, `PROC MEANS` skewness, `PROC RANK` tie, and HAC covariance conventions during validation. Keep the SAS-compatible baseline separate from any cleaned or improved variant.
