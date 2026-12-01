#!/bin/bash
#SBATCH --job-name=eis_ff3
#SBATCH --time=08:00:00
#SBATCH --nodes=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=128G
#SBATCH --output=logs/%x_%j.out

# Paper's residual definition: skewness/vol from each stock's FF3 regression over the T-month window,
# then the same tests as build.sbatch and a side-by-side comparison with the Barra version.
# Needs results/panel.parquet and signal_T{T}.parquet from build.sbatch.
#   mkdir -p logs && sbatch build_ff3.sbatch
cd "$SLURM_SUBMIT_DIR"
set -a; source ../.env; set +a
PY=../optimizer/.venv/bin/python

$PY build_signal.py --T 60 24 --resid ff3
$PY run_tests.py --T 60 --resid ff3
$PY run_tests.py --T 24 --resid ff3
$PY compare_resid.py --T 60
$PY compare_resid.py --T 24
