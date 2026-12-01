# Expected idiosyncratic skewness

Replication of Boyer, Mitton & Vorkink (2010, RFS), "Expected Idiosyncratic Skewness", inside the BYU Silver Fund framework with [`sf-quant`](https://github.com/BYUSilverFund/sf-quant). Authors: Anders Neuenschwander, Andrew Criddle.

## Pipeline (run on Fulton from this folder, venv `../optimizer/.venv`, env `../.env`)

| Step | File | Output in `results/` |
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
