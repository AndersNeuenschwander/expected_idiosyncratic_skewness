#!/bin/bash
#SBATCH --job-name=eis_pooled_signal
#SBATCH --time=12:00:00
#SBATCH --nodes=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=128G
#SBATCH --output=logs/%x_%j.out

# Monthly pooled Fama-MacBeth version of the daily signal (build_daily_skew.py --refit monthly_pooled).
# Reuses the daily cache's feature files, so submit it after build_daily_skew.sbatch has finished.
# Writes results/train_2000_2019/active_backtests_T60/monthly_pooled_signal_cache/: signals_*.parquet,
# pooled_monthly_coefficients.csv, fama_macbeth_pooled.csv
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8
.venv/bin/python -u build_daily_skew.py --refit monthly_pooled \
    --features results/train_2000_2019/active_backtests_T60/daily_signal_cache/features
