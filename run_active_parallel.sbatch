#!/bin/bash
#SBATCH --job-name=eis_active_par
#SBATCH --time=04:00:00
#SBATCH --nodes=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --array=0-169
#SBATCH --output=logs/%x_%A_%a.out

# Andy's run_active_backtest.py (unchanged), split into 30-day chunks instead of 180:
# tasks 0-84 = active book, 85-169 = long_only book (85 x 30 days covers 2010-2019 with room to spare).
# Chunks that start past the last trading day exit cleanly, so a dependent finalize job still runs.
# From ~/Projects/eis_andy:  sbatch --dependency=afterok:<signal job> run_active_parallel.sbatch
# Extra runner arguments (e.g. the monthly pooled signal):  sbatch --export=ALL,BT_ARGS="--signals ... --out ..." ...
set -uo pipefail
cd "$SLURM_SUBMIT_DIR"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
PER_BOOK=85
CHUNK=30
BOOKS=(active long_only)
BOOK=${BOOKS[$((SLURM_ARRAY_TASK_ID / PER_BOOK))]}
IDX=$((SLURM_ARRAY_TASK_ID % PER_BOOK))
LOG=$(mktemp)
.venv/bin/python -u run_active_backtest.py --frequency daily --book "$BOOK" \
    --optimization-chunk "$IDX" --chunk-size "$CHUNK" --execute ${BT_ARGS:-} 2>&1 | tee "$LOG"
rc=${PIPESTATUS[0]}
if [ "$rc" -ne 0 ] && grep -q "starts beyond" "$LOG"; then
    echo "chunk $IDX ($BOOK) starts after the last snapshot: nothing to do"
    rc=0
fi
rm -f "$LOG"
exit "$rc"
