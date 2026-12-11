# Research Report

**Project Title:**  Expected Idiosyncratic Skewness
**Author(s):**  Anders Neuenschwander and Andy Criddle
**Date:**  12/10/26
**Version:**  1

---

## 1. Summary

Following to Boyer et al., we investigated expected idiosyncratic skewness as a signal for predicting future excess returns. Our results suggest that expected idiosyncratic skewness performs badly in portfolio construction during the out-of-sample period following publication of the paper.

### Key Metrics

| Metric | Value | Notes |
|------|------|------|
| Primary: fund information ratio (long-only, monthly, 5% TE target) | **0.34** (t = 1.67) | Model 4, Sep 1995 – Dec 2019, gross: +1.94%/yr active return, 5.74% TE. Model 6 and the Barra-residual signals are negative over 2000/2010 – 2019. |
| Secondary: mean monthly rank IC | **0.078** (NW t = 10.9) | Model 4, 1995 – 2019; positive in 77% of months. Model 6: 0.047 (t = 4.9). Boyer's own forecast: 0.068 (t = 10.2). |
| Value-weighted Q1 − Q5 return / FF3 alpha | **0.80% / 1.18% per month** (t = 1.71 / 4.07) | Model 4, 1995 – 2019. Paper (1988 – 2005): 0.67% (t = 2.91) / about 1.00%. Model 6, 2000 – 2019: 0.59% / 0.96%. |
| Correlation with Boyer's forecast | **0.71** | Model 6, 2000 – 2005 (target about 0.9; model 4 is about 0.9 month by month). |

## 2. Data Requirements

For this project, we require estimates of idiosyncratic return. Typically, this is residualizing returns against the Fama French 3 factors. We also use momentum estimates, turnover, lagged idiosyncratic skewness over the past 5 years, and lagged idiosyncratic volatility over the past 5 years. While Boyer et al. use SIC codes as industry exposures, we use the Barra sector factor exposures as a stand-in. These are all available or able to be estimated through data in the sf-quant package.
 
---

## 3. Approach / System Design

**Economic idea.** Investors overpay for lottery-like stocks: stocks whose firm-specific returns have a small chance of a very large payoff. If so, stocks with high *expected* idiosyncratic skewness should earn low future returns, and low-skew stocks high returns. Boyer, Mitton & Vorkink (2010) show this in 1988–2005: value-weighted, the lowest expected-skewness quintile beats the highest by 0.67%/month (t = 2.91), with an FF3 alpha of about 1%/month. For the fund, the signal is meant mainly as a filter: underweight overvalued lottery stocks inside the long-only book.

**Why a forecast, not lagged skewness.** Realized idiosyncratic skewness is unstable from one window to the next, so sorting on last period's skewness gives little. Following the paper, we forecast skewness five years ahead with a cross-sectional regression.

**Pipeline (paper method):**
1. **Idiosyncratic returns.** Each stock's daily CRSP returns are regressed on the Fama-French three factors (sf-quant `load_fama_french`) over a 60-month window, requiring at least 250 days. The residuals give idiosyncratic volatility `iv` and skewness `is`.
2. **Forecasting regression (paper Table 2).** Each month t, regress `is_t` on characteristics measured at t−60: `is`, `iv`, momentum, turnover, small- and mid-cap dummies, a NASDAQ dummy, and (model 6) industry dummies.
3. **Forecast.** Apply month t's coefficients to today's characteristics to get E_t[is_(t+60)]. This uses only information available at t, so there is no look-ahead.
4. **Test.** Sort stocks into quintiles each month and measure next-month returns (paper Table 3). Also run Fama-MacBeth return regressions on E[is] with controls (paper Table 7).
5. **Fund backtest.** score = −z(E[is]) (low expected skew = high expected return). alpha = IC · score · specific risk. Optimize with the sf-quant optimizer and Barra risk model: zero active beta, active weights summing to zero, 5% tracking-error target, in long-only and long-short ("active") books.

**Signal variants:**

| Variant | Residuals | Industries | Universe | Formation months |
|---|---|---|---|---|
| Model 6 (Barra industries) | CRSP returns vs FF3 | Barra sector exposures (stand-in for SIC) | CRSP stocks matched to Barra | Jul 2000 – Nov 2019 |
| Model 4 (no industries) | CRSP returns vs FF3 | none | all CRSP common stocks (NYSE/AMEX/NASDAQ) | Jan 1995 – Nov 2019 |
| Boyer's posted forecast | Boyer's own (`predskew.txt`) | Boyer's SIC-based industries | Boyer's sample | Jul 2000 – Nov 2019 |
| Barra daily refit (`T60_price5_russell`) | Barra specific returns | Barra sectors | Russell, price > $5 | 2010 – 2019 |
| Barra monthly pooled (`T60_monthly_pooled`) | Barra specific returns | Barra sectors | same | 2010 – 2019 (pooled Fama-MacBeth coefficients) |

**Design decisions and trade-offs:**
- **Barra sectors instead of SIC codes.** sf-quant has no SIC, NAICS, or GICS codes, so model 6 maps each stock to its Barra sector. This loses stocks that can't be matched to Barra by ticker, and the regression can't be estimated in 22 of 233 months between 2000 and 2019.
- **Model 4 as a robustness check.** It drops industries entirely, so it keeps the full CRSP universe and can start in 1995.
- **Start dates.** Barra data starts in mid-1995, and the 60-month lag pushes model 6's first forecast to July 2000. The Barra-residual signals need further history and start in 2010.
- **Hold-out.** 2020 onward is held out as the test set and was never read.
- **Costs.** All results are gross: no transaction costs or turnover penalties.

---

## 4. Code Structure

Code lives in Andy's repository (`eis_andy/`). It runs on BYU's Fulton supercomputer through Slurm, with the `sf-quant` package for data, risk model, and optimizer.

```
eis_andy/
├── project_config.py                 # sf-quant data paths (ROOT, DATABASE)
├── skew_lib.py                       # residual moments, regressions, helpers
├── build_daily_skew.py               # Barra-residual E[is], daily refit or --refit monthly_pooled
├── active_backtest.py                # optimizer inputs, rebalance schedule, interval returns (5% TE, zero beta)
├── backtest_reporting.py             # performance tables and charts per backtest
├── run_active_backtest.py            # Barra-signal fund backtests (daily/weekly/monthly × active/long-only)
├── run_ff3_monthly_backtest.py       # CRSP/FF3 signal fund backtest, monthly (--model model4 | model6)
├── run_cumulative_ic.py              # cumulative IC
├── results_tables.py                 # Table 7 market-excess version, FF3-alpha quintile table, Boyer correlation
├── make_results_notebook.py          # generates results_overview_v4.ipynb
├── export_results_snapshot.py        # copies aggregated (non-stock-level) results to results_snapshot/
├── *.sbatch                          # Slurm job chains (ff3_model4.sbatch, ff3_model6.sbatch, ...)
├── boyer_replication/
│   ├── build_initial_regressions.py  # FF3 residual is/iv, characteristics, forecasting regressions (model 6)
│   ├── run_expected_return_regressions.py   # E[is] forecasts + Table 7 return regressions
│   ├── run_quintile_backtest.py      # Table 3 quintile portfolios (EW/VW, monthly + daily)
│   ├── compare_predskew.py           # correlation with Boyer's predskew.txt
│   ├── run_model4.py                 # model 4 (no industries), 1995-2019, + fund signal cache
│   ├── run_model6_2000_2019.py       # model 6 extended to 2000-2019
│   ├── build_model6_signal_cache.py  # model 6 fund signal cache
│   ├── run_boyer_signal_quintiles.py # quintiles sorted on Boyer's posted forecast
│   └── predskew.txt                  # Boyer's posted forecasts
├── results_overview_v4.ipynb         # all tables and charts
└── results_snapshot/                 # aggregated results committed to GitHub (no CRSP/Barra stock-level data)
```

**Workflow:**
1. Model 6 replication: `build_initial_regressions.py` → `run_expected_return_regressions.py` → `run_quintile_backtest.py` → `compare_predskew.py`.
2. Model 4 and extensions: `run_model4.py`, `run_model6_2000_2019.py`, `run_boyer_signal_quintiles.py`.
3. Fund backtests: `bash ff3_model4.sbatch` and `bash ff3_model6.sbatch`. Each chains signal → 25 or 20 yearly optimization chunks per book → finalize.
4. Results: `python make_results_notebook.py`, then open `results_overview_v4.ipynb` and Run All. Without access to Fulton, the notebook reads `results_snapshot/` automatically.

**Checks.** Every rebalance logs the manual's post-optimization checks: active weights sum to 0, active beta 0, ex-ante TE = 5%, minimum total weight ≥ 0 for long-only. All backtests pass.

---

## 5. Results / Evaluation

All results are gross of costs. The training sample ends December 2019.

### 5.1 Replication of the forecast
- **Forecasting regression (Table 2).** Signs match the paper: lagged `is` +, `iv` +, momentum −, small and mid-cap +. Model 4, 1995–2019, average monthly coefficients: is 0.043 (significant in 52% of months), iv 19.8 (100%), mom −0.26 (83%), small 0.87 (100%), medium 0.32 (72%); adjusted R² 0.11.
- **Correlation with Boyer's forecast.** Model 6 vs `predskew.txt`, July 2000 – November 2005: **0.71** over 117,286 stock-months. Our mean E[is] is 0.57 vs Boyer's 0.93; RMSE 0.59.

![Monthly correlation with Boyer's forecast, and stock-month scatter](figures/boyer_correlation.jpg)

*Figure 1. Left: monthly Pearson (solid) and Spearman (dotted) correlation of our E[is] with Boyer's posted forecast. Model 6 averages about 0.7 and model 4 about 0.9. Right: model 6 vs Boyer, stock-months.*

### 5.2 Return regressions (Table 7, model 6, Jul 2000 – Nov 2019, 211 months)
Fama-MacBeth regressions of next-month return (%) on E[is]. Newey-West t-stats in parentheses.

| Model | E[is] coefficient |
|---|---|
| E[is] only | −0.398 (−1.56) |
| + 1-month iv | −0.308 (−1.59) |
| + iv + log size | −0.419 (−2.09) |
| + all controls | −0.436 (−2.20) |

The sign is negative, as in the paper: higher expected skewness means lower return. It becomes significant only after controlling for size and short-term volatility.

### 5.3 Quintile portfolios (Table 3 layout), value-weighted, monthly %, NW t-stats

| | Model 6, Jul 2000 – Nov 2019 | | | | Model 4, Jan 1995 – Nov 2019 | | | |
|---|---|---|---|---|---|---|---|---|
| E[is] quintile | Return | t | FF3 α | t | Return | t | FF3 α | t |
| Low | 0.80 | 2.97 | 0.22 | 3.00 | 0.99 | 4.22 | 0.15 | 3.86 |
| 2 | 0.85 | 2.75 | 0.20 | 2.81 | 0.86 | 2.46 | −0.24 | −2.20 |
| 3 | 0.55 | 1.38 | −0.26 | −2.96 | 0.59 | 1.28 | −0.67 | −4.09 |
| 4 | 0.33 | 0.79 | −0.48 | −3.25 | 0.46 | 0.88 | −0.80 | −3.44 |
| High | 0.22 | 0.38 | −0.74 | −3.15 | 0.19 | 0.32 | −1.03 | −3.81 |
| **Low − High** | **0.59** | **1.58** | **0.96** | **3.53** | **0.80** | **1.71** | **1.18** | **4.07** |

Paper (1988–2005): Low − High 0.67 (t 2.91), FF3 α about 1.00.

- Value-weighted returns fall almost monotonically from low to high expected skewness, and the FF3 alpha of the spread is large and significant. The **raw** spread, however, is not significant at 5%.
- Equal-weighted, the spread is weaker: model 6 0.63%/month (t 1.39); model 4 −0.06%/month (t −0.12).
- The cumulative Q1 − Q5 return is concentrated in 2000–2003 and 2008–2009. The spread pays in market crashes and gives much of it back in recoveries, consistent with the market-downturn exposure noted in section 6.

![Model 6 quintile returns and cumulative Q1-Q5](figures/quintiles_model6.jpg)

*Figure 2. Model 6 (Barra industries), Jul 2000 – Nov 2019. Top: mean monthly return by quintile, equal- and value-weighted, with the paper's 1988–2005 value-weighted numbers. Bottom: cumulative low-minus-high return.*

![Model 4 quintile returns and cumulative Q1-Q5](figures/quintiles_model4.jpg)

*Figure 3. Model 4 (no industries), Jan 1995 – Nov 2019. Same layout. The value-weighted spread pays off mainly in 2000–2002 and 2008, while the equal-weighted spread loses steadily.*
- **Boyer's own posted forecast, Jul 2000 – Nov 2019 (233 months):** sorting on his signal over the same months shows no monotonic pattern. Q4 has the highest return, and the equal-weighted cumulative Q1 − Q5 return is negative (about −30%). Our model 4 and model 6 spreads are larger than his over this period. *[Fill in exact returns and alphas from notebook section 1e.]*

![Boyer's posted forecast, cumulative Q1-Q5](figures/quintiles_boyer_signal.jpg)

*Figure 4. Quintiles sorted on Boyer's own posted forecast, Jul 2000 – Nov 2019: cumulative low-minus-high return, equal- and value-weighted.*

### 5.4 Fund backtests (sf-quant optimizer, 5% TE target, zero active beta, gross)

| Signal | Rebalance | Book | Period | Active return %/yr | TE % | IR | t |
|---|---|---|---|---|---|---|---|
| Model 4 (CRSP/FF3) | monthly | long-only | Sep 1995 – Dec 2019 | +1.94 | 5.74 | 0.34 | 1.67 |
| Model 4 (CRSP/FF3) | monthly | active | Sep 1995 – Dec 2019 | +1.22 | 7.24 | 0.17 | 0.83 |
| Model 6 (Barra industries) | monthly | long-only / active | Jul 2000 – Dec 2019 | about +1.7 / −1.2 (cumulative log return +33% / −24%, from Figure 5) | | | |
| Barra daily refit | daily | long-only | 2010 – 2019 | −2.20 | 5.13 | −0.43 | −1.35 |
| Barra daily refit | weekly | long-only | 2010 – 2019 | −1.79 | 5.03 | −0.36 | −1.13 |
| Barra daily refit | monthly | long-only | 2010 – 2019 | −3.57 | 4.93 | −0.72 | −2.28 |
| Barra daily refit | daily / weekly / monthly | active | 2010 – 2019 | −1.90 / −0.98 / −1.78 | 5.7–5.8 | −0.33 / −0.17 / −0.31 | |
| Barra monthly pooled | daily / weekly / monthly | long-only | 2010 – 2019 | −2.61 / −2.58 / −2.85 | 5.1–5.3 | −0.50 / −0.50 / −0.54 | |
| Barra monthly pooled | daily / weekly / monthly | active | 2010 – 2019 | −2.32 / −2.07 / −2.19 | 5.6–5.8 | −0.40 / −0.36 / −0.39 | |

- Model 4's positive long-only IR (0.34) comes almost entirely from **1995–2003**. Cumulative active return is about flat after 2003, and the long-short book gives back most of its 2012 gains by 2019.
- Every Barra-residual variant **loses** money over 2010–2019, across all rebalancing frequencies and both books, with IRs of −0.2 to −0.7.
- Note: Andy's original `performance_summary.csv` annualizes weekly and monthly results with 252 periods, which overstates their IR. The numbers above use 52 and 12 periods.
- *[Add: turnover and drawdown tables from the notebook and sf-quant summary tables.]*

![Model 4 vs model 6 fund backtests](figures/fund_backtest_model4_vs_model6.jpg)

*Figure 5. Monthly fund backtests (5% TE target, zero active beta, gross). Top: cumulative active log return for the long-short (active) and long-only books. Bottom: long-only fund vs benchmark, cumulative log return. Both signals earn most of their active return before 2004 (model 4) or by 2012 (model 6), and give much of it back afterwards.*

### 5.5 Information coefficient (IC)
Each month: rank correlation between the score −E[is] (low expected skewness = high expected return) and the next month's CRSP return. A positive IC means the signal works in the expected direction. t-stats are Newey-West with 4 lags. IC IR = mean IC / std × √12.

| Signal | Formation months | Months | Mean IC | NW t | IC IR | % months IC > 0 | Cumulative IC | Stocks / month |
|---|---|---|---|---|---|---|---|---|
| Model 6 (Barra industries) | Jul 2000 – Nov 2019 | 211 | 0.047 | 4.93 | 1.21 | 64.9 | 9.86 | 2,557 |
| Model 4 (no industries) | Jan 1995 – Nov 2019 | 299 | 0.078 | 10.87 | 2.26 | 76.9 | 23.17 | 4,480 |
| Boyer's posted forecast | Jul 2000 – Nov 2019 | 233 | 0.068 | 10.15 | 2.28 | 79.8 | 15.88 | 4,059 |

![Cumulative rank IC](figures/cumulative_ic.jpg)

*Figure 6. Cumulative rank IC of −E[is] with next-month return, by formation month.*

- All three signals have a steady, strongly significant positive IC throughout 2000–2019, with no sign of decay. Model 4 and Boyer's forecast are about as strong as each other. Model 6, which covers only Barra-matched (larger) stocks, is weaker.
- This contrasts with the weak value-weighted quintile spreads (5.3) and fund backtests (5.4). The rank IC weights every stock equally, so it is dominated by the many small stocks, where the effect is strongest. The fund trades a cap-weighted, Barra-covered universe under a tracking-error budget, where much less of the signal is left.

---

## 6. Performance Discussion

We found that expected idiosyncratic skewness provided a positive cumulative IC; however, the performance of the quintiles and the backtest over the train set of years did not inspire confidence. The quintiles indicate a clear exposure to market downturn, even if the betas may be reasonable in scale. At present, this signal is not sufficiently strong to justify consideration of the test set of years.

---

## 7. Limitations

Notably, we do not yet have a method for accessing SIC codes. As such, we have not yet attained about .9 correlation with Dr. Boyer's signal. Moving forwards, accessing SIC codes from CRSP and ensuring that our data aligns strictly with that used to produce Dr. Boyer's signal, and addressing the performance of the resulting signal, will be necessary to set aside or move forward with this strategy.

---

## 8. Future Work

- **Close the gap to Boyer's forecast.** Get SIC codes (CRSP `siccd` or Compustat through WRDS), rebuild model 6 with Fama-French industries, and target a correlation of 0.9 or more with `predskew.txt`.
- **Diagnose the post-2003 decay.** Split the sample (pre/post publication, pre/post 2010) and test whether the spread is just a crash hedge: regress Q1 − Q5 on market returns in down vs up months, and add momentum and betting-against-beta factors.
- **Isolate the skewness effect.** Residualize the score on 1-month idiosyncratic volatility, size, and Barra style exposures (paper section 4) to check it isn't just the idiosyncratic-volatility puzzle.
- **Combine lottery measures.** Blend expected skewness with expected windowed max idiosyncratic return (already built in `build_windowed_max_idio_return.py`) and check whether the combined IC survives the long-only constraint.
- **Implementation realism.** If any variant shows promise, add transaction costs and turnover limits before touching the 2020+ test set.

---

## Appendix (Optional)

### A. Additional Results

### B. Experimental Details

### C. Reproducibility Notes
