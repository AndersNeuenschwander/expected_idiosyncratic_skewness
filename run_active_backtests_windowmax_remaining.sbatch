#!/bin/bash
#SBATCH --job-name=eis_T60_wmax_tail
#SBATCH --time=24:00:00
#SBATCH --nodes=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=128G
#SBATCH --array=0-13
#SBATCH --output=logs/%x_%A_%a.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4
CHUNK=$((SLURM_ARRAY_TASK_ID % 7 + 14))
BOOK_INDEX=$((SLURM_ARRAY_TASK_ID / 7))
BOOKS=(active long_only)
.venv/bin/python -u run_active_backtest.py \
 --frequency daily --book "${BOOKS[$BOOK_INDEX]}" \
 --out results/train_2000_2019/active_backtest_windowmax_T60 \
 --signals results/train_2000_2019/active_backtests_T60/daily_windowed_max_cache \
 --signal-version daily_windowed_max_T60_avg_fmb_v2 --alpha-mode ic_is \
 --optimization-chunk "$CHUNK" --chunk-size 180 --execute
