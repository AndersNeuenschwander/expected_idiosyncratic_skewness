#!/bin/bash
#SBATCH --job-name=eis_diag
#SBATCH --time=04:00:00
#SBATCH --nodes=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --output=logs/%x_%j.out

# After run_backtest.sbatch (and run_variants.sbatch, if run). Picks up every results/weights_T{T}_*.parquet.
#   mkdir -p logs && sbatch diagnostics.sbatch
cd "$SLURM_SUBMIT_DIR"
set -a; source ../.env; set +a
PY=../optimizer/.venv/bin/python
$PY diagnostics.py --T 60
$PY diagnostics.py --T 24
