# Boyer, Mitton & Vorkink direct replication

This folder is reserved for a direct replication of Boyer, Mitton & Vorkink (2010), “Expected Idiosyncratic Skewness” (*Review of Financial Studies*).

The existing project pipeline is a research implementation with Barra and FF3 variants; it is not yet a verified direct replication. Keep replication-specific code, configuration, and outputs here, separate from the existing pipeline.

## Replication requirements to resolve

- Match the paper's sample period, security universe, filters, and return data.
- Construct daily Fama–French three-factor residuals and the paper's idiosyncratic skewness measure.
- Match the paper's 60-month forward outcome and predictor dating precisely.
- Match the paper's predictor set, including turnover, exchange indicator, size, momentum, volatility, and industry controls as specified in the paper.
- Reproduce the expected-skewness estimation and return-prediction tests, including portfolio sorts and reported inference.
- Record each difference from the paper and any data limitation before interpreting results.

No replication scripts or results have been copied from the current pipeline. Add them here as they are implemented and validated against the paper.

## Initial data work (December 2026)

The sf-quant input inventory is saved in `sf_quant_inventory.json`. CRSP daily/monthly partitions are available through 2019 and include `permno`; CRSP events include daily share/exchange-code/ticker updates. Daily FF3 factors start in July 1963. No historical SIC field was found. The current forecast model uses month-end Barra sector exposures, matched conservatively to CRSP through unique date/ticker links. Barra sector categories are not equivalent to the paper's French FF17 classifications. Event codes are point-in-time updates and must be attached as of each return date, not exact-date inner-joined.

`build_initial_regressions.py` constructs monthly CRSP inputs and daily FF3 sufficient statistics, measures trailing 60-calendar-month residual skewness/volatility with the 250-observation floor, and estimates monthly cross-sectional models with lagged Barra industry indicators. The 2024 methodology defines coefficients by outcome month t, estimated from predictors at t−60; those coefficients are applied to predictors at t to forecast the forward t+1 through t+60 window. The yearly sufficient-statistic and moment files are resumable under `results/`.

The initial results are in `results/summary_barra_industry.csv` and `results/monthly_coefficients_barra_industry.csv`. Industry categories are derived from sf-quant's 59 Barra sector exposures, assigned to the largest positive sector exposure at the latest available date in each month, and mapped to CRSP PERMNOs through unique dated tickers. This is a proxy for the paper's Ken French 17-industry indicators, not an exact match. The paper-comparable `%sig` is the share of monthly coefficients significant at 5% with the average coefficient's sign.

`run_expected_return_regressions.py` estimates Fama–MacBeth next-month return models. It indexes first-stage coefficients by the realized-skewness outcome month and applies those coefficients to same-month predictors, as described in Boyer's 2024 methodology. Due to historical Barra exposure coverage and the CRSP ticker join, the signal sample begins later than the paper's original sample. The full Table 7 remains unavailable because firm-level book-to-market and several factor-loading controls are absent.

After generating signals, `compare_predskew.py` compares expected idiosyncratic skewness with the supplied `predskew.txt` file by month and PERMNO. The supplied reference file spans January 1978–December 2023; sf-quant daily FF3 coverage currently limits this pipeline to 2019.

## Full pre-2020 Barra-sector run

The sf-quant exposure partitions cover June 1995–December 2019. The intersection of their sector-factor names is 59 factors; all 59 are present in every annual partition, so no categories were removed for rotation. The first-stage run uses the largest positive exposure as each security's monthly industry category, with a no-intercept set of observed category dummies. Because the regression uses predictors lagged 60 months, the first usable outcome month is July 2000. The paper comparison window therefore contains only 45 estimable monthly cross-sections. Outputs are `summary_barra_common_sectors.csv`, `monthly_coefficients_barra_common_sectors.csv`, and `predskew_comparison_summary.csv` under `results/`.

The available Fama–French five-factor file contains daily factor returns (`Mkt-RF`, SMB, HML, RMW, CMA, RF); HML is the value factor return, not a firm-level book-to-market characteristic. The `ten_k_filings` table is filing metadata/text rather than structured book equity, and CRSP tables do not carry book equity. Thus an individual stock B/M regressor is still unavailable and has not been added to the return regressions. A stock's HML factor loading could be estimated as a separate control, but it is not interchangeable with B/M.

The `results/refined_screen/` run approximates the other executable SAS screens: it includes daily returns exactly at −100%, requires positive turnover in fit and forecast samples, and screens on nonmissing total-return skewness in addition to the 250-day threshold. `screen_comparison.md` shows that this changes the first-stage average N only from about 3,406 to 3,403 and barely moves average coefficients; the refined available-control expected-return coefficient is −0.752 (HAC t = −3.07), versus −0.620 (t = −2.60) under the original screen. SIC and historical name joins remain omitted. The quintile backtest was not rerun on the refined forecasts.

`run_quintile_backtest.py` now produces equal- and value-weighted quintile returns in both monthly and daily frequency, using monthly signal formation and next-month returns. Daily weights drift with returns within each holding month; missing daily returns are omitted and observed weights renormalized (coverage is saved). Results are in `results/quintile_backtest_comparison.md`, `results/quintile_backtest_summary.csv`, and the monthly/daily return series. The paper's value-weighted monthly Q1−Q5 reference is 0.67% (t=2.91); our value-weighted spread is positive but much smaller and insignificant. These are research sorts, with no costs or risk adjustments.

The paper's Table 2 predictor values and interpretation are in `paper_reference.md`. It does not publish a single t-statistic for each average first-stage coefficient; it reports `%sig`. Table 7 and Table 3 provide Newey–West / portfolio t-statistics for downstream expected-return analysis, which remains deferred.

## Persistent analysis of `REPRODUCE_SKEW_PIPELINE.md`

Treat that brief as the working specification for the **top-level supplied SAS pipeline** only. It describes a coefficient-date convention that differs from the newer `methodology-2024.pdf`. This active Python forecast implementation follows the 2024 document: coefficients are indexed by outcome month t and applied at t, with no additional +60-month coefficient shift. The portfolio test uses returns in month t+1. These separate horizons must not be conflated.

The direct SAS reproduction should preserve CRSP common-stock screens, effective-dated name joins, daily FF3 residual regressions, SAS-compatible moment/rank conventions, the 250-observation window eligibility threshold, the exact 11-month momentum window, summed daily turnover, NASDAQ and size indicators, SIC-based industry mappings, all eight cross-sectional model variants, and the specified portfolio weighting/spread/inference. Treat details marked unresolved in the source brief as validation items, not settled assumptions.

This is materially distinct from the existing main pipeline: it is bounded to 2000–2019 and uses the project's Barra-first moment and predictor construction, omits turnover and NASDAQ, and does not implement the SAS CRSP screens, exact SIC mappings, complete eight-model specification, or SAS portfolio tables. The optional FF3 residual path alone does not make it a direct reproduction. The replication target described in the brief instead uses CRSP inputs and training signal months January 1973–December 2018, with forward labels through December 2023; the archive itself lacks the CRSP/SAS datasets and authoritative final outputs, so numerical reproduction cannot be claimed until comparable inputs and reference results are available.

Known top-level SAS blockers to retain in view: `getskew.sas` contains `llibname` where `libname` is intended, and `xreg2.sas` exits at an active `endsas;` before its later regression/prediction code. Follow the intended downstream code only with those deviations explicitly documented. Use the source brief's validation sequence and keep any cleaned/improved specification separate from the SAS-compatible baseline.
