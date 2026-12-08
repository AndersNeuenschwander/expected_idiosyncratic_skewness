# Boyer, Mitton & Vorkink reference estimates

Source: local copy `ssrn-1089071.pdf`, *Expected Idiosyncratic Skewness* (2010), Tables 2, 3, and 7. Figures below are transcribed from the paper; they are benchmarks, not results from this project's data.

## First-stage skewness prediction (Table 2, Panel A; baseline, T=60)

The planned no-industry comparison is Model 4, because SIC industry controls are unavailable. Model 6 is the paper's preferred specification with industry dummies, shown below as a contextual benchmark.

### Model 4 (no industry dummies; direct specification match)

| Predictor | Average coefficient | Paper's `%sig` |
|---|---:|---:|
| Lagged idiosyncratic skewness `is_(t-60)` | 0.084 | 0.949 |
| Lagged idiosyncratic volatility `iv_(t-60)` | 9.903 | 0.834 |
| Momentum `mom_(t-60)` | -0.001 | 0.631 |
| Turnover `turn_(t-60)` | -0.382 | 0.129 |
| NASDAQ dummy | -0.162 | 0.613 |
| Small-firm dummy | 0.814 | 1.000 |
| Medium-firm dummy | 0.385 | 0.793 |

### Model 6 (preferred paper specification; industry dummies included)

| Predictor | Average coefficient | Paper's `%sig` | Interpretation |
|---|---:|---:|---|
| Lagged idiosyncratic skewness `is_(t-60)` | 0.081 | 0.894 | Positive; `%sig` is fraction of monthly estimates significant at 5% with the same sign as average |
| Lagged idiosyncratic volatility `iv_(t-60)` | 8.987 | 0.770 | Positive |
| Momentum `mom_(t-60)` | -0.001 | 0.631 | Negative |
| Turnover `turn_(t-60)` | -0.333 | 0.120 | Negative |
| NASDAQ dummy | -0.180 | 0.571 | Negative |
| Small-firm dummy | 0.827 | 1.000 | Positive |
| Medium-firm dummy | 0.387 | 0.782 | Positive |
| Industry indicators | Included | — | Table reports no pooled coefficient |

**The paper does not report a conventional single t-statistic for each Table 2 average coefficient.** It reports average coefficients and `%sig`, the share of monthly cross-sectional coefficients significant at 5% and matching the average sign. Those values should not be mislabeled as t-statistics. Table 2 reports average 3,244 observations per month and adjusted R² of 0.152 for Model 6.

The selected Table 2 predictor evidence is from the baseline sample, Jan 1988–Dec 2005. The full-data robustness Model 8 is Dec 1934–Dec 2005 and gives (coefficient; `%sig`): `is` (0.066; 0.573), `iv` (7.542; 0.558), momentum (-0.001; 0.325), turnover (-0.194; 0.045), NASDAQ (-0.116; 0.724), small (0.592; 0.783), medium (0.281; 0.616); adjusted R² 0.097.

## Expected skewness in next-month return regressions (Table 7, individual stocks)

The full individual-stock model (Table 7, Model 6) reports expected idiosyncratic skewness coefficient **-0.297**, with Newey–West t-statistic **-1.77**. Model 5 reports **-0.350** (t = **-1.82**). These are second-stage return-prediction coefficients, not first-stage coefficients predicting realized skewness.

## Quintile return reference (Table 3)

For baseline-sample value-weighted portfolios sorted on expected idiosyncratic skewness, low-minus-high mean monthly return is **0.67 percentage points**, t = **2.91**. This is a portfolio spread benchmark, not a regression coefficient.
