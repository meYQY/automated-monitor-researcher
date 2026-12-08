#!/bin/bash
#SBATCH --partition=cpu_preempt
#SBATCH --open-mode=append
#SBATCH --requeue
set -euo pipefail
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH APPTAINER_BIND SINGULARITY_BIND
exec "$1" "$2" --sub-dir "$3" --shard "${SLURM_ARRAY_TASK_ID:?}" --resume
