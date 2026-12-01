#!/bin/bash
#SBATCH --job-name=eis_build
#SBATCH --time=06:00:00
#SBATCH --nodes=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=128G
#SBATCH --output=logs/%x_%j.out

# Steps 1-4. From ~/Projects/expected_idiosyncratic_skewness:  mkdir -p logs && sbatch build.sbatch
cd "$SLURM_SUBMIT_DIR"
set -a; source ../.env; set +a
PY=../optimizer/.venv/bin/python

$PY build_signal.py --T 60 24
$PY run_tests.py --T 60
$PY run_tests.py --T 24
