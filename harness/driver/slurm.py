"""Thin Slurm wrapper used by gpu_job and by evaluator tracking. Shells out with a cleaned environment so the site's
default bind list (/scratch, /projects, ...) never leaks into a container (harness LOG.md: BASH_ENV re-injects it).

Injectable so tests use a FakeSlurm instead of the real cluster. The real one needs sbatch / sacct / squeue / scancel.
"""
from __future__ import annotations

import os
import subprocess

CLEAN_DROP = ("APPTAINER_BINDPATH", "SINGULARITY_BINDPATH", "APPTAINER_BIND", "SINGULARITY_BIND", "BASH_ENV")

# Slurm states that mean the job is finished unsuccessfully.
BAD = ("FAILED", "CANCELLED", "TIMEOUT", "NODE_FAIL", "OUT_OF_ME", "PREEMPTED", "BOOT_FAIL", "DEADLINE")


def clean_env(extra: dict | None = None) -> dict:
    env = {k: v for k, v in os.environ.items()
           if k not in CLEAN_DROP and not k.startswith(("APPTAINERENV_", "SINGULARITYENV_"))}
    env.update(extra or {})
    return env


class SlurmScheduler:
    def submit(self, sbatch_path: str, argv: list[str] | None = None) -> str:
        cmd = ["sbatch", "--parsable", sbatch_path, *(argv or [])]
        out = subprocess.run(cmd, check=True, capture_output=True, text=True, env=clean_env()).stdout
        return out.strip().split(";")[0]

    def cancel(self, job_id: str) -> None:
        subprocess.run(["scancel", str(job_id)], capture_output=True, text=True, env=clean_env())

    def poll(self, job_id: str) -> dict:
        """{"state": str, "elapsed_h": float}. Prefers sacct; falls back to squeue for a still-queued job."""
        try:
            out = subprocess.run(["sacct", "-n", "-P", "-X", "-j", str(job_id), "-o", "State,ElapsedRaw"],
                                 capture_output=True, text=True, env=clean_env(), timeout=60).stdout
        except (OSError, subprocess.TimeoutExpired):
            out = ""
        for line in out.splitlines():
            state, _, raw = line.partition("|")
            if state.strip():
                sec = int(raw) if raw.strip().isdigit() else 0
                return {"state": state.split()[0], "elapsed_h": sec / 3600.0}
        try:
            sq = subprocess.run(["squeue", "-h", "-j", str(job_id), "-o", "%T"],
                                capture_output=True, text=True, env=clean_env(), timeout=60).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            sq = ""
        return {"state": sq.split()[0] if sq else "UNKNOWN", "elapsed_h": 0.0}

    def detail(self, job_id: str) -> dict:
        """sacct's State / ExitCode / Reason / AdminComment / SystemComment of a job: why a worker ended (logged)."""
        keys = ("State", "ExitCode", "Reason", "AdminComment", "SystemComment")
        try:
            out = subprocess.run(["sacct", "-n", "-P", "-X", "-j", str(job_id), "-o", ",".join(keys)],
                                 capture_output=True, text=True, env=clean_env(), timeout=60).stdout
        except (OSError, subprocess.TimeoutExpired):
            out = ""
        line = next((x for x in out.splitlines() if x.strip()), "")
        return dict(zip(keys, line.split("|"))) if line else {}

    def est_start(self, job_id: str) -> str:
        """squeue --start's estimate for a pending job as an ISO UTC time, or "" when Slurm has none."""
        try:
            out = subprocess.run(["squeue", "--start", "-h", "-j", str(job_id), "-o", "%S"], capture_output=True,
                                 text=True, env=clean_env({"TZ": "UTC"}), timeout=60).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return out if out[:2] == "20" else ""

    def pending_reason(self, job_id: str) -> str:
        try:
            return subprocess.run(["squeue", "-h", "-j", str(job_id), "-o", "%r"], capture_output=True, text=True,
                                  env=clean_env(), timeout=60).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return ""
