#!/bin/bash
# The AMR brain: one CPU Slurm job that runs the agent loop and resubmits itself. The 6-hour limit below matches the
# run configs' brain_time_limit_h (6). On a preemptible partition the cluster may stop the job at any time; a requeue
# under the same job id (SLURM_RESTART_COUNT > 0) chains no second successor.
# It submits its own successor up front with afterany, so a crash, preemption or time-limit hit is picked up by the
# next job, which resumes the run from state.json. The successor exits immediately if the run is already complete.
#
#   bash harness/driver/launch_run.sh CONFIG.yaml      (preferred: it passes the config's cpu_cores / ram_gb to sbatch)
#   AMR_RUN_CONFIG=/path/to/amr/runs/<run>/config.yaml sbatch driver/brain.sbatch
# CPU/RAM: the briefing promises the AMR cfg cpu_cores / ram_gb (config.example.yaml: 32 / 120), and the sandbox runs
# inside this job's allocation, so the defaults below equal those example values and the successor chain re-requests
# the config's values (brain.py logs the actual allocation as a brain_job_resources event and warns on a shortfall).
#SBATCH --job-name=amr-brain
#SBATCH --account=YOUR_ACCOUNT
#SBATCH --partition=cpu
#SBATCH --qos=cpu48
#SBATCH --cpus-per-task=32
#SBATCH --mem=120G
#SBATCH --time=06:00:00
#SBATCH --output=%x-%j.out
#SBATCH --open-mode=append
#SBATCH --no-requeue   # a requeued brain would chain a 2nd successor (two brains on one run); the afterany successor resumes instead
set -uo pipefail
# The site re-injects /scratch binds via BASH_ENV; drop it (and any stray bind vars) before touching apptainer.
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH APPTAINER_BIND SINGULARITY_BIND

: "${AMR_RUN_CONFIG:?set AMR_RUN_CONFIG to the config.yaml of the run}"
# The host venv has PyYAML; the node's system python3 may not. Override with AMR_PY if the venv lives elsewhere.
YPY="${AMR_PY:-/path/to/amr/venv/bin/python}"; [ -x "$YPY" ] || YPY=python3
cfg() { "$YPY" -c "import yaml,sys;v=yaml.safe_load(open(sys.argv[1])).get(sys.argv[2]);print(sys.argv[3] if v is None else v)" "$AMR_RUN_CONFIG" "$1" "$2"; }
ROOT=$(cfg root .) || exit 1
RUN_ID=$(cfg run_id "") || exit 1
[ -n "$RUN_ID" ] || { echo "no run_id in $AMR_RUN_CONFIG"; exit 1; }
RUN_DIR="$ROOT/runs/$RUN_ID"
PY=$(cfg host_python "$YPY")
H=$(cfg harness_dir "$ROOT/harness") || exit 1   # the run's own harness copy (config harness_dir)
THIS="$H/driver/brain.sbatch"
mkdir -p "$RUN_DIR"

# Already finished? Do not start, do not chain another successor.
if [ -f "$RUN_DIR/DONE" ]; then
  echo "run $RUN_ID already complete; exiting"
  exit 0
fi
# Paused on the brain's budget (config brain.pause_on_budget; brain.py wrote the marker): exit at once and chain no
# successor, so the chain drains. driver/resume_brain.sh starts a new chain once the marker is deleted.
if [ -f "$RUN_DIR/PAUSED_BUDGET" ]; then
  echo "run $RUN_ID is paused on its brain budget ($RUN_DIR/PAUSED_BUDGET); exiting"
  exit 0
fi

# Bound the chain: a brain that crashes at startup would otherwise resubmit itself forever.
N=$(cat "$RUN_DIR/brain_jobs.count" 2>/dev/null || echo 0); N=$((N + 1)); echo "$N" > "$RUN_DIR/brain_jobs.count"
if [ "$N" -gt "${AMR_MAX_BRAIN_JOBS:-30}" ]; then
  echo "brain job #$N exceeds AMR_MAX_BRAIN_JOBS=${AMR_MAX_BRAIN_JOBS:-30}; not starting (check the logs)"
  exit 1
fi

# Chain the successor now (afterany: it starts whether this job ends cleanly or dies). It no-ops if DONE appears.
if [ -z "${AMR_NO_RESUBMIT:-}" ] && [ "${SLURM_RESTART_COUNT:-0}" -eq 0 ]; then
  # the briefed resources (cfg cpu_cores / ram_gb, as launch_run.sh requests for the first job) and this run's log dir
  AMR_RUN_CONFIG="$AMR_RUN_CONFIG" sbatch --dependency=afterany:"$SLURM_JOB_ID" --kill-on-invalid-dep=yes \
    --cpus-per-task="$(cfg cpu_cores 32)" --mem="$(cfg ram_gb 120)G" \
    --account="$(cfg brain_account YOUR_ACCOUNT)" --partition="$(cfg brain_partition cpu)" \
    --qos="$(cfg brain_qos cpu48)" \
    --output="$RUN_DIR/logs/brain-%j.out" "$THIS" || echo "WARN: could not queue successor"
fi

export AMR_BRAIN_JOB_START=$(date +%s)
"$PY" "$H/driver/brain.py" --config "$AMR_RUN_CONFIG"
