# Replication 2

Fresh implementation of expected lottery-payoff forecasts and their return tests.
This directory has its own specification and outputs. The existing
`boyer_replication` code is useful for comparison, but is not imported as the
implementation.

## Source material

| Source | Use here | Limit |
| --- | --- | --- |
| `../boyer_replication/methodology-2024.pdf` | FF3 residual moments, 60-month forecast, monthly coefficient timing, common-share and predictor definitions | Describes the author's posted estimates, not every subsequent research variant |
| [Boyer's SAS repository](https://github.com/boyerb/skew), extracted under `references/skew-main/` | Primary source for program order, screens, timing, and portfolio calculations | Requires licensed CRSP data and has active early exits in the supplied code |
| `../boyer_replication/REPRODUCE_SKEW_PIPELINE.md` | Existing analysis of the top-level SAS workflow | Secondary account checked against the extracted code in `SOURCE_AUDIT.md` |
| `../Christofferson Was Right (1).pdf` | Proposed windowed-maximum forecasts, multiple horizons, combined anti-lottery signals, and portfolio tests | Research proposal, not a fitted model specification or a result to reproduce |
| `../boyer_replication/predskew.txt` | External stock-month forecast benchmark where dates and PERMNOs overlap | Different industry taxonomy and possibly different input universe |

No single document is treated as ground truth. Each run will record the exact
definition used, sample dates, data coverage, and comparison target.

## Starting scope

The first implementation uses the previously agreed inputs: CRSP ordinary
common shares (share codes 10/11), daily Fama–French three-factor residuals
from sf-quant, and available data through 2019. Barra sector exposures are a
dated industry proxy when historical SIC is unavailable. The main forecast
horizon is 60 calendar months; expected returns are measured in month `t+1`.

The 2024 methodology and top-level SAS code use different labels for the same
monthly fit: the document labels coefficients by the realized outcome month;
SAS labels them by the predictor month and joins them to signals 60 months
later. `SOURCE_AUDIT.md` shows this translation. A forecast for a future
60-month return distribution must use information observable by the end of
signal month `t`. Windowed maximum idiosyncratic return, alternative horizons,
volatility normalization, and forecast combinations are separate research
variants.

## Pipeline boundaries

1. Inventory source fields, date coverage, units, and security identifiers.
2. Construct a dated common-stock panel and daily FF3 residuals.
3. Compute historical idiosyncratic skewness, volatility, and windowed maximum
   over specified calendar windows, with observation counts and missingness.
4. Compute monthly momentum, summed daily turnover, size terciles, NASDAQ,
   and dated Barra industry and factor exposures.
5. Fit monthly cross-sectional forecast models with explicit training-label,
   coefficient-availability, and signal dates. Save fit samples and coefficients.
6. Compare forecasts with `predskew.txt` on matched stock-months. Report match
   coverage, bias, correlation, and differences by period and size.
7. Estimate next-month Fama–MacBeth return regressions and monthly value- and
   equal-weighted quintile returns. Daily portfolios are supplementary.
8. Only after the individual forecasts are established, evaluate proposed
   windowed-max variants and forecast combinations on a held-out period.

## Open source and data questions

- Coefficients should be stored with both the SAS predictor month and the
  outcome/availability month. Joining a coefficient by the wrong label adds
  an unintended 60-month lag even though the source formulations agree after
  date translation.
- The 2024 document uses French 17 industries; Barra sectors are a substitute.
  Security matching and sector coverage need explicit diagnostics.
- The presentation lists additional firm details, factor exposures, forecast
  horizons, and Bayesian model averaging without complete parameter choices.
  Those choices must be registered before evaluating the variants.
- The user-supplied `skew-main (1).zip` has been extracted to
  `references/skew-main/`. The code-level audit and archive checksum are in
  `SOURCE_AUDIT.md`. The archive has no licensed CRSP datasets or authoritative
  SAS output tables, so numerical agreement remains a separate question.

## Current state

Specification and direct SAS source comparison established. No regression or
backtest results in this directory are yet claimed.
