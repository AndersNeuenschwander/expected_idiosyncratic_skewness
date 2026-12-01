#!/bin/bash
#SBATCH --job-name=eis_backtest
#SBATCH --time=12:00:00
#SBATCH --nodes=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --array=0-3
#SBATCH --output=logs/%x_%A_%a.out

# Step 5, after build.sbatch finishes. One array task per (T, book):
#   mkdir -p logs && sbatch run_backtest.sbatch
cd "$SLURM_SUBMIT_DIR"
set -a; source ../.env; set +a
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4

TS=(60 60 24 24)
BOOKS=(long_only long_short long_only long_short)
../optimizer/.venv/bin/python run_backtest.py --T ${TS[$SLURM_ARRAY_TASK_ID]} --book ${BOOKS[$SLURM_ARRAY_TASK_ID]}
