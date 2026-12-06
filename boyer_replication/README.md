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
