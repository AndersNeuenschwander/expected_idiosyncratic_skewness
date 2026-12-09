#!/bin/bash
# CRSP FF3 model-4 signal (1995-2019) + quintile/regression tests + monthly fund backtest, as one Slurm chain.
# Submit from ~/Projects/eis_andy AFTER andy_boyer has finished:   bash ff3_model4.sbatch
#   1. ff3_m4_signal   boyer_replication/run_model4.py  (Table 2/7/3 on model 4, CRSP->Barra link, signal cache)
#   2. ff3_m4_bt       array 0-49: 25 twelve-month chunks x {active, long_only}
#   3. ff3_m4_final    returns, reports -> results/train_2000_2019/active_backtest_results_ff3_model4/
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p logs
PY=.venv/bin/python
S=$(sbatch --parsable --job-name=ff3_m4_signal --time=8:00:00 --cpus-per-task=8 --mem=96G --output=logs/%x_%j.out \
    --wrap="$PY -u boyer_replication/run_model4.py")
A=$(sbatch --parsable --dependency=afterok:$S --job-name=ff3_m4_bt --array=0-49 --time=4:00:00 --cpus-per-task=2 \
    --mem=24G --output=logs/%x_%A_%a.out \
    --wrap='BOOKS=(active long_only); B=${BOOKS[$((SLURM_ARRAY_TASK_ID / 25))]}; C=$((SLURM_ARRAY_TASK_ID % 25)); OMP_NUM_THREADS=2 '"$PY"' -u run_ff3_monthly_backtest.py --book $B --chunk $C --chunk-size 12')
F=$(sbatch --parsable --dependency=afterok:$A --job-name=ff3_m4_final --time=4:00:00 --cpus-per-task=4 --mem=64G \
    --output=logs/%x_%j.out --wrap="$PY -u run_ff3_monthly_backtest.py --finalize")
echo "submitted: signal $S -> backtest array $A -> finalize $F"
