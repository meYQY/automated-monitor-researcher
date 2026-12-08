#!/bin/bash
# Resume a run paused on its brain budget (config brain.pause_on_budget: brain.py wrote runs/<run_id>/PAUSED_BUDGET,
# exited 0, and the afterany chain drained). On a cluster login node, after topping up the API account:
#   1. raise brain.budget_usd in the RUN's config, runs/<run_id>/config.yaml (the copy every brain job reads at start;
#      the source config under harness*/runs/ is not read again);
#   2. delete runs/<run_id>/PAUSED_BUDGET;
#   3. bash <harness_dir>/driver/resume_brain.sh <root>/runs/<run_id>/config.yaml
# It submits a new brain chain only: no GPU allocation is queued or released, /ws, the briefing and the findings are not
# touched. The brain resumes from state.json: run clock (the pause is not on it), iteration counter, registries,
# budgets, the allocations it holds. Refuses while the marker exists, when the cap is still spent, when the run is
# complete, or while a brain job of this run is queued or running. DRY_RUN=1: the checks, then print the sbatch only.
set -euo pipefail
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH
CONF=${1:?usage: resume_brain.sh <root>/runs/<run_id>/config.yaml}
PY=${AMR_PY:-/path/to/amr/venv/bin/python}
cfg() { "$PY" -c "import yaml,sys;v=yaml.safe_load(open(sys.argv[1])).get(sys.argv[2]);print(sys.argv[3] if v is None else v)" "$CONF" "$1" "$2"; }
real() { "$PY" -c "import os,sys;print(os.path.realpath(sys.argv[1]))" "$1"; }
ROOT=$(cfg root /path/to/amr); RUN_ID=$(cfg run_id ""); H=$(cfg harness_dir "$ROOT/harness")
[ -n "$RUN_ID" ] || { echo "no run_id in $CONF"; exit 1; }
RUN=$ROOT/runs/$RUN_ID
[ "$(real "$CONF")" = "$(real "$RUN/config.yaml")" ] || {
  echo "pass the run's own config $RUN/config.yaml (the brain reads that copy; raise brain.budget_usd there), not $CONF"
  exit 1; }
[ -f "$RUN/state.json" ] || { echo "no $RUN/state.json: nothing to resume"; exit 1; }
[ ! -f "$RUN/DONE" ] || { echo "run $RUN_ID is complete ($RUN/DONE): nothing to resume"; exit 1; }
[ ! -f "$RUN/PAUSED_BUDGET" ] || {
  echo "$RUN/PAUSED_BUDGET still exists: raise brain.budget_usd in $RUN/config.yaml, delete the marker, run this again"
  exit 1; }
# the cap the next brain will read (driver/budget.py, from this config) against the spend in state.json
"$PY" -c "
import sys, yaml
sys.path.insert(0, sys.argv[1])
from state import State
from budget import Budget
b = Budget(State(sys.argv[3]), yaml.safe_load(open(sys.argv[2])))
spent, cap = (b.anthropic_spent(), b.anthropic_cap) if b.brain_provider == 'anthropic' else (b.brain_spent(), b.brain_cap)
limit = ' without a run cap' if cap is None else f' of {cap:g}'
print(f'brain budget ({b.brain_provider}): spent {spent:.4f} USD{limit}; run clock {b.elapsed_hours():.2f} h of '
      f'{b.run_seconds / 3600:g} h; iteration {b.state.data[\"iteration\"]} done')
if b.brain_exhausted():
    sys.exit('the brain budget is still spent: raise brain.budget_usd in ' + sys.argv[2] + ' first')
" "$H/driver" "$CONF" "$RUN/state.json"
# never two brains on one run: no brain job of this run (its output goes to $RUN/logs/) may be queued or running
IDS=$(squeue -u "$USER" -h -n amr-brain -o "%i") || { echo "squeue failed: not submitting"; exit 1; }
LIVE=""
for id in $IDS; do
  if scontrol show job "$id" 2>/dev/null | grep -qF "StdOut=$RUN/logs/"; then LIVE="$LIVE $id"; fi
done
[ -z "$LIVE" ] || {
  echo "brain job(s)$LIVE of $RUN_ID still queued or running (with the marker gone, a queued one resumes the run itself" \
       "when it starts): leave it, or scancel it and run this again"
  exit 1; }
SB=(sbatch --cpus-per-task="$(cfg cpu_cores 32)" --mem="$(cfg ram_gb 128)G"
    --account="$(cfg brain_account YOUR_ACCOUNT)" --partition="$(cfg brain_partition cpu)"
    --qos="$(cfg brain_qos cpu48)" --output="$RUN/logs/brain-%j.out" "$H/driver/brain.sbatch")
if [ -n "${DRY_RUN:-}" ]; then
  echo "DRY_RUN: would AMR_RUN_CONFIG=$RUN/config.yaml ${SB[*]} (it queues its own afterany successor)"
  exit 0
fi
AMR_RUN_CONFIG="$RUN/config.yaml" "${SB[@]}"
