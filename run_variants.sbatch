#!/bin/bash
#SBATCH --job-name=eis_variants
#SBATCH --time=12:00:00
#SBATCH --nodes=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --array=0-3
#SBATCH --output=logs/%x_%A_%a.out

# Backtest variants for T=60 (base run: run_backtest.sbatch).
#   0,1  raw lagged skew as the score (the sort that survived FF5+mom), long-only / long-short
#   2,3  E_skew score averaged over 3 months + turnover penalty kappa = 0.002 (~10 bp / sqrt(1/4 yr))
#   mkdir -p logs && sbatch run_variants.sbatch
cd "$SLURM_SUBMIT_DIR"
set -a; source ../.env; set +a
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4

BOOKS=(long_only long_short long_only long_short)
ARGS=("--signal score_is" "--signal score_is" "--smooth 3 --kappa 0.002" "--smooth 3 --kappa 0.002")
../optimizer/.venv/bin/python run_backtest.py --T 60 --book ${BOOKS[$SLURM_ARRAY_TASK_ID]} ${ARGS[$SLURM_ARRAY_TASK_ID]}
