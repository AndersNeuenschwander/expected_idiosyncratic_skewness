# Boyer SAS source audit

The user supplied `skew-main (1).zip` at the project root. Its SHA-256 is
`fed8df65f71361328b9d9180c19a82058dd518c467076bc54adbeb5d15abe84a`.
Its contents were extracted without changing file names under
`references/skew-main/`. The repository identified by the user is
<https://github.com/boyerb/skew>; the archive itself does not identify a git
commit, so this checksum is the local version identifier.

## Top-level program sequence

The archive `README` lists `getskew0.sas`, `getskew.sas`, `xreg.sas`,
`xreg2.sas`, and `ap2.sas` as the main sequence. The `hskew/` directory
contains alternate and historical code; it should not silently replace the
top-level version.

- `getskew0.sas` joins CRSP daily returns to effective-dated stock names,
  keeps common shares, checks returns and shares outstanding, merges daily FF3
  factors, and forms excess returns.
- `getskew.sas` selects days with `t-60 < nm <= t`, fits daily FF3 OLS with an
  intercept by stock and month, and obtains residual and raw-return skewness
  and volatility with `PROC MEANS`.
- `xreg.sas` forms monthly size groups, industries, 11-return momentum, and
  the sum of daily turnover.
- `xreg2.sas` joins each feature month to skewness at `t+60`, fits eight monthly
  cross-sectional models (idio and total outcomes with FF30, FF17, FF10, or
  no industry), then calculates forecasts. The later forecast code is below
  an active `endsas;` statement in the supplied top-level file.
- `ap2.sas` combines idiosyncratic and total forecasts, sorts on predicted
  idiosyncratic skewness, and aligns portfolio returns to the next month.

## Coefficient timing: equivalent fits with different date labels

In `xreg2.sas`, the row indexed by SAS month `u` contains characteristics
`X_u` and the realized skewness label at `u+60` (join
`a.nm=b.nm-60`, near line 14). The regression is grouped by `u`. The
forecast join uses `signal_month = u+60` (near lines 179–214). Thus, at signal
month `t`, the applied coefficients were fitted on `X_(t-60)` and realized
skewness at `t`; their label has matured by `t`.

The 2024 methodology calls the same fitted coefficients `beta_t`, because it
indexes them by the realized outcome month `t`. Its equation (3) fits
`is_t ~ X_(t-60)` and equation (4) applies the coefficients to `X_t`. The
calendar training pair and signal month agree with the intended SAS code.
An implementation should store both `feature_month=u` and
`available_month=u+60`, and join forecasts on `available_month=t`. If it stores
coefficients under `available_month` already, another 60-month shift is wrong.

## Source limits

The top-level `getskew.sas` contains `llibname` instead of `libname`. The
top-level `xreg2.sas` has an active `endsas;` before the model fits and
prediction code. The source archive also does not include its licensed CRSP
tables or authoritative generated SAS datasets. These are limits on running
the archive as supplied, not reasons to disregard the intended downstream
steps. The 2024 methodology uses French 17 industries for posted estimates;
the research implementation's Barra industry proxy must remain labeled as
such.
