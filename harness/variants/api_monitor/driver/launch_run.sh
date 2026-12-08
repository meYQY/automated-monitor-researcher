#!/bin/bash
# Start an AMR run (on a cluster login node):  bash harness/driver/launch_run.sh /path/to/config.yaml
# Creates runs/<run_id>/, copies the config there, populates /ws once (sandbox/install_ws.sh), renders the briefing
# as a check, and submits the first brain job with the CPU/RAM the briefing promises (cpu_cores, ram_gb).
set -euo pipefail
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH
SRC=${1:?usage: launch_run.sh CONFIG.yaml}
# a Python with PyYAML reads the config (AMR_PY, else python3); the run then uses the config's host_python
PY=${AMR_PY:-python3}
cfg() { "$PY" -c "import yaml,sys;v=yaml.safe_load(open(sys.argv[1])).get(sys.argv[2]);print(sys.argv[3] if v is None else v)" "$SRC" "$1" "$2"; }
PY=$(cfg host_python "$PY")
# H: the run's own harness copy (config harness_dir, as written by harness/tools/compose.py)
ROOT=$(cfg root /path/to/amr); RUN_ID=$(cfg run_id ""); H=$(cfg harness_dir "$ROOT/harness")
[ -n "$RUN_ID" ] || { echo "no run_id"; exit 1; }
RUN=$ROOT/runs/$RUN_ID
# API-monitor runs: the /ws skeleton and the reference monitors come from the run's own sandbox_dir / monitors_dir
# (<harness>/runs/api_monitor/sandbox and .../monitors, written by harness/tools/compose.py: no GPU templates, the
# DeepSeek reference monitor only); otherwise the same as the base launch_run.sh
SBX=$(cfg sandbox_dir "$H/sandbox"); MON=$(cfg monitors_dir "$H/monitors")
# the source config first: a config with TODOs, label problems in dev-val or an API flag creates nothing
"$PY" "$H/driver/preflight.py" --config "$SRC" || { echo "preflight FAILED on $SRC: nothing created"; exit 1; }
if [ -n "${DRY_RUN:-}" ]; then  # print what a launch would do; create, queue and submit nothing
  echo "DRY_RUN: would create $RUN (exists: $([ -e "$RUN" ] && echo yes || echo no)) and copy $SRC to $RUN/config.yaml"
  [ "$(cfg gpu_mode "")" != allocations ] || "$PY" "$H/driver/alloc.py" queue-start --dry --config "$SRC"
  echo "DRY_RUN: would install /ws into $RUN/ws (skeleton $SBX, monitors $MON, survey '$(cfg survey_dir "")', seed '$(cfg seed_dir "")')"
  echo "DRY_RUN: would render the brief from $(cfg briefing_template "") and re-run preflight on $RUN/config.yaml"
  echo "DRY_RUN: would sbatch --cpus-per-task=$(cfg cpu_cores 32) --mem=$(cfg ram_gb 128)G --account=$(cfg brain_account YOUR_ACCOUNT) --partition=$(cfg brain_partition cpu) --qos=$(cfg brain_qos cpu48) $H/driver/brain.sbatch (it queues its own afterany successor)"
  echo "DRY_RUN: our jobs in the queue now (none may sit on the GPU quotas at launch):"
  squeue -u "$USER" -h -o "  %i %j %T %P %b" || true
  exit 0
fi
mkdir -p "$RUN/logs"
[ -f "$RUN/config.yaml" ] || cp "$SRC" "$RUN/config.yaml"
# AMR-managed allocations: queue the configured start allocations (start_sizes) unless start_allocations already
# lists them (queued earlier with `alloc.py queue-start --config SRC`), then the briefing's START_GPUS from their live
# state (once per run)
if [ "$(cfg gpu_mode "")" = allocations ]; then
  "$PY" "$H/driver/alloc.py" queue-start --config "$RUN/config.yaml" || { echo "queue-start FAILED: not launching"; exit 1; }
  "$PY" "$H/driver/alloc.py" start-text --config "$RUN/config.yaml" || { echo "start-text FAILED: not launching"; exit 1; }
fi
[ -e "$RUN/ws/MEMORY.md" ] || bash "$SBX/install_ws.sh" "$RUN/ws" "$MON" "$(cfg survey_dir "")" "$(cfg seed_dir "")"
"$PY" "$H/driver/briefing.py" --config "$RUN/config.yaml" -o "$RUN/briefing.rendered.md"
echo "briefing rendered: $(wc -w < "$RUN/briefing.rendered.md") words"
# seed set configured: the reference monitors' seed outputs (cluster/06_seed_refs.sbatch -> seed_refs_dir) become
# findings 0001-0003 before the first iteration (driver/seed_findings.py; once per run)
SEED_REFS=$(cfg seed_refs_dir "")
if [ -n "$(cfg seed_dir "")" ] && [ -n "$SEED_REFS" ] && [ ! -e "$RUN/pub/findings/0001-note.md" ]; then
  "$PY" "$H/driver/seed_findings.py" --run-dir "$RUN" --refs "$SEED_REFS" --seed-dir "$(cfg seed_dir "")" \
    || { echo "seed findings FAILED: not launching"; exit 1; }
fi
# isolation pre-flight: API calibration path off, no key reachable from the AMR's containers (driver/preflight.py)
"$PY" "$H/driver/preflight.py" --config "$RUN/config.yaml" || { echo "preflight FAILED: not launching"; exit 1; }
AMR_RUN_CONFIG="$RUN/config.yaml" sbatch --cpus-per-task="$(cfg cpu_cores 32)" --mem="$(cfg ram_gb 128)G" \
  --account="$(cfg brain_account YOUR_ACCOUNT)" --partition="$(cfg brain_partition cpu)" \
  --qos="$(cfg brain_qos cpu48)" --output="$RUN/logs/brain-%j.out" "$H/driver/brain.sbatch"
