#!/bin/bash
# One evaluator shard (array task). Args: <host python> <shard.py> <submission dir>. Submitted by launch.py.
# (Slurm runs a spooled copy of this file, so paths come in as arguments.)
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH APPTAINER_BIND SINGULARITY_BIND  # BASH_ENV re-injects /scratch binds
exec "$1" "$2" --sub-dir "$3" --shard "${SLURM_ARRAY_TASK_ID:-0}"
