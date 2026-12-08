#!/bin/bash
#SBATCH --job-name=amr-posthoc-gpu
#SBATCH --requeue
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=120G
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x-%j.out
# Site-specific: some clusters want a preemption comment or a QOS for requeueable jobs (for example
# --comment=preemption=yes;requeue=true on ours); add it on the sbatch command line.
# Held-out scoring of a finished run inside ONE GPU job: score_run.py --local runs every part here, one per GPU of this
# job, so no CPU coordinator job and no further Slurm jobs are needed. Set the account, partition / QOS and GPU type for
# your cluster on the command line; the default asks for one preemptible A100 (scored submissions survive a requeue,
# the rest rerun whole). Use a long enough per-trajectory wall cap for the GPU (we used 78 min on an A100, 30 on an H200).
#   sbatch --account=YOUR_ACCOUNT --export=ALL,HARNESS_DIR=/path/to/code/harness,AMR_ROOT=/path/to/amr,RUN_DIR=...,\
#       HELDOUT=/path/to/set_dir,NAME=in_domain_heldout,WALL_CAP_MIN=78 scoring/score_gpu.sbatch
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH
set -euo pipefail
umask 077  # the per-row outputs carry gold indices
R=${AMR_ROOT:?set AMR_ROOT}; H=${HARNESS_DIR:?set HARNESS_DIR to the harness directory}
EXTRA=()
[ -z "${PRELIM:-}" ] || EXTRA+=(--prelim)
[ -z "${EXCLUSIVE:-}" ] || EXTRA+=(--exclusive-heldout)
[ -z "${WALL_CAP_MIN:-}" ] || EXTRA+=(--wall-cap-min "$WALL_CAP_MIN")
[ -z "${PKG:-}" ] || EXTRA+=(--pkg "$PKG" --label "${LABEL:-ref}")
[ -z "${CONTROL_SUBSETS:-}" ] || EXTRA+=(--control-subsets "$CONTROL_SUBSETS")
[ -n "${NO_CLEANUP:-}" ] || EXTRA+=(--cleanup)
nvidia-smi --query-gpu=index,name,memory.total --format=csv || true
PY=${AMR_PY:-$R/venv/bin/python}; [ -x "$PY" ] || PY=python3
exec "$PY" "$(dirname "$H")/scoring/score_run.py" --local --run-dir "${RUN_DIR:?}" --heldout-dir "${HELDOUT:?}" \
  --name "${NAME:-heldout}" --shards "${SHARDS:-2}" --sids "${SIDS:-}" "${EXTRA[@]}"
