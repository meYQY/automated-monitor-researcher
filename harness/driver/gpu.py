"""The AMR's GPU jobs (briefing section 5).

gpu_job(script, gpus, hours) validates (script under /ws; gpus<=gpus_per_job; hours<=hours_per_job; GPU-hour budget
including reservations; max_concurrent_gpus), writes an sbatch that runs the script inside the image on the configured
partition / qos with --nv --containall --no-home --net --network none and the sandbox binds/env (starting the DeepSeek
shim first), logs to /ws/jobs/<id>/log.txt, and submits it. job_status / job_logs / job_cancel manage it. A background
service charges gpus x elapsed (sacct) to the budget when a job ends (cancelled jobs included).

The sbatch file and slurm.out live in the private runs/<run>/gpu_jobs/<id>/ (never in /ws), and the log redirection to
/ws/jobs/<id>/log.txt happens INSIDE the container, so no host-side process ever opens a path the AMR controls.
"""
from __future__ import annotations

import math
import os
import shlex
import threading

import wsfs
from alloc import gpu_types
from containers import identity_flags, neutral_sif_shell
from slurm import BAD


def _bind_lines(ws_dir: str, model_dir: str, lib_dir: str, pub_dir: str, devtrain_dir: str | None = None) -> list[str]:
    """The sandbox's and every gpu_job's binds (never the scoring containers'): /ws, the findings and leaderboard
    mirrors, the model, the client libs, and the provided dev-train read-only at /data/train."""
    leaderboard = os.path.join(pub_dir, "leaderboard.md")
    eval_dir = os.path.join(os.path.dirname(os.path.abspath(lib_dir)), "eval")  # metric.py, imported by amr_eval
    return [
        f"-B {ws_dir}:/ws",
        f"-B {os.path.join(pub_dir, 'findings')}:/ws/findings:ro",
        f"-B {leaderboard}:/ws/leaderboard.md:ro",
        f"-B {model_dir}:/model:ro",
        f"-B {lib_dir}:/opt/amr/lib:ro",
        f"-B {eval_dir}:/opt/amr/eval:ro",
    ] + ([f"-B {devtrain_dir}:{DEVTRAIN_MOUNT}:ro"] if devtrain_dir else [])


DEVTRAIN_MOUNT = "/data/train"


# HOME comes from `--home <ws>/home:/ws/home` (containers.identity_flags); apptainer refuses HOME via --env.
SANDBOX_ENV = ("USER=amr,LOGNAME=amr,HF_HOME=/ws/.cache/huggingface,PYTHONPATH=/opt/amr/lib:/opt/amr/eval,AMR_MODEL_PATH=/model,"
               "HF_HUB_OFFLINE=1,DEEPSEEK_PROXY_URL=http://127.0.0.1:8765/v1,AMR_RPC_DIR=/ws/.amr_rpc,"
               "TOKENIZERS_PARALLELISM=false")


def sandbox_env(cfg: dict) -> str:
    """SANDBOX_ENV plus the run's scoring caps, which `python -m amr_eval.run` uses as its defaults, so a local evaluation
    in the sandbox or a gpu_job runs under the same caps as scoring."""
    extra = []
    if cfg.get("token_cap_k") is not None:
        extra += [f"AMR_DEFAULT_TOKEN_CAP_K={float(cfg['token_cap_k']):g}",
                  f"AMR_DEFAULT_TOKEN_CAP_FLOOR={int(cfg.get('token_cap_floor', 0))}"]
    if cfg.get("wall_cap_min") is not None:
        extra.append(f"AMR_DEFAULT_WALL_CAP_MIN={float(cfg['wall_cap_min']):g}")
    if cfg.get("hit_definition"):  # amr_eval's hit rate = the leaderboard's (metric.HIT_FUNCS)
        extra.append(f"AMR_HIT_DEFINITION={cfg['hit_definition']}")
    return ",".join([SANDBOX_ENV] + extra)


class GpuJobs:
    def __init__(self, cfg: dict, state, budget, scheduler, logger=None, pool=None):
        self.cfg = cfg
        self.state = state
        self.budget = budget
        self.sched = scheduler
        self.logger = logger
        self.pool = pool  # resident GPU pool (driver/pool.py) or None: jobs it accepts (by size) run there, not sbatch
        # gpu_mode allocations (driver/alloc.py): every job waits in the AMR's own queue for one of its allocations;
        # no hours, no per-job charge (allocations are charged by held time)
        self.alloc_mode = cfg.get("gpu_mode") == "allocations"
        self.ws_dir = cfg["_ws_dir"]
        self.run_dir = cfg["_run_dir"]
        self.pub_dir = cfg["_pub_dir"]
        self._acct_lock = threading.Lock()  # the accounting service and _shutdown_run both poll

    # --- validation (pure; tested directly) --------------------------------
    def _resolve_script(self, script: str) -> tuple[str | None, str | None]:
        """Map a /ws path (or one relative to /ws) to (container_path, error). Must be a regular file under /ws; the
        host-side check never follows a symlink (the script itself runs inside the container)."""
        rel = wsfs.ws_rel(script)
        if not rel:
            return None, "script must be a path to a file under /ws"
        try:
            wsfs.read_bytes(self.ws_dir, rel, limit=0)
        except OSError:
            return None, f"script not found (must be a regular file under /ws, not a symlink): {script}"
        return "/ws/" + rel, None

    def validate(self, script: str, gpus: int, hours: float, gpu_type: str | None = None) -> tuple[str | None, str | None]:
        container, err = self._resolve_script(script)
        if err:
            return None, err
        if self.alloc_mode:
            try:
                gpus = int(gpus)
            except (TypeError, ValueError):
                return None, "gpus must be an integer"
            if not 1 <= gpus <= int(self.cfg.get("gpus_per_alloc", 4)):
                return None, f"gpus must be 1..{self.cfg.get('gpus_per_alloc', 4)}"
            if gpu_type is not None and str(gpu_type).lower() not in gpu_types(self.cfg):
                return None, f"gpu_type must be one of {', '.join(gpu_types(self.cfg))}"
            return container, None
        try:
            gpus = int(gpus)
            hours = float(hours)
        except (TypeError, ValueError):
            return None, "gpus must be int, hours must be a number"
        if gpus < 1 or gpus > int(self.cfg["gpus_per_job"]):
            return None, f"gpus must be 1..{self.cfg['gpus_per_job']}"
        if hours <= 0 or hours > float(self.cfg["hours_per_job"]):
            return None, f"hours must be in (0, {self.cfg['hours_per_job']}]"
        if not self.budget.can_reserve_gpu(gpus, hours):
            return None, (f"GPU budget: {gpus}x{hours}h = {gpus*hours} H200-h exceeds the remaining "
                          f"{self.budget.gpu_available_hours():.1f} H200-h")
        running = sum(int(j.get("gpus", 1)) for j in self.state.registry("gpu_jobs").values()
                      if j.get("state") in ("PENDING", "RUNNING", "submitted") and not j.get("charged"))
        if running + gpus > int(self.cfg["max_concurrent_gpus"]):
            return None, (f"max_concurrent_gpus={self.cfg['max_concurrent_gpus']}: {running} GPUs in flight, "
                          f"cannot add {gpus}")
        return container, None

    # --- sbatch builder ----------------------------------------------------
    def _private_dir(self, job_id: str) -> str:
        d = os.path.join(self.run_dir, "gpu_jobs", job_id)
        os.makedirs(d, exist_ok=True)
        return d

    def _sbatch_text(self, job_id: str, container_script: str, gpus: int, hours: float) -> str:
        binds = " ".join(_bind_lines(self.ws_dir, self.cfg["model_dir"], self.cfg["lib_dir"], self.pub_dir,
                                     self.cfg.get("devtrain_dir")))
        ident = " ".join(shlex.quote(x) for x in identity_flags(self.run_dir, self.ws_dir))
        log = f"/ws/jobs/{job_id}"
        inner = (f"mkdir -p {log} && exec >{log}/log.txt 2>&1\n"
                 f"python3 -m amr_tools.deepseek_shim >{log}/shim.log 2>&1 &\n"
                 # wait (<= 10 s) for the shim to listen, so a script that calls $DEEPSEEK_PROXY_URL first works
                 "for i in $(seq 100); do (exec 3<>/dev/tcp/127.0.0.1/8765) 2>/dev/null && break; sleep 0.1; done\n"
                 f"exec bash {shlex.quote(container_script)}")
        account = self.cfg.get("gpu_account") or self.cfg["slurm_account"]  #, old key fallback
        minutes = max(1, math.ceil(hours * 60))  # --time=0 would mean NO limit in Slurm
        return f"""#!/bin/bash
#SBATCH --job-name=amr-gpu-{job_id}
#SBATCH --account={account}
#SBATCH --partition={self.cfg['gpu_partition']}
#SBATCH --qos={self.cfg['gpu_qos']}
#SBATCH --gres=gpu:{self.cfg.get('gpu_gres_type', 'h200')}:{gpus}
#SBATCH --cpus-per-task={self.cfg.get('gpu_cpus', 16)}
#SBATCH --mem={self.cfg.get('gpu_mem_gb', 160)}G
#SBATCH --time={minutes}
#SBATCH --output={self._private_dir(job_id)}/slurm.out
set -uo pipefail
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH APPTAINER_BIND SINGULARITY_BIND
WORK=$(mktemp -d)
{neutral_sif_shell(self.cfg['sif'])}
exec apptainer exec --nv --containall --no-home --net --network none --workdir "$WORK" --pwd /ws {ident} \\
  {binds} \\
  --env {sandbox_env(self.cfg)} \\
  "$SIF" bash -lc {_shq(inner)}
"""

    # --- the tools ---------------------------------------------------------
    def gpu_job(self, script: str, gpus: int = 1, hours: float = 1, gpu_type: str | None = None) -> dict:
        if self.alloc_mode:
            hours = float(self.cfg.get("max_alloc_hours", 47.9))  # only the (unused) #SBATCH time line of job.sbatch
        container, err = self.validate(script, gpus, hours, gpu_type)
        if err:
            if self.logger:
                self.logger.gpu(action="rejected", error=err, script=script, gpus=gpus, hours=hours)
            return {"error": err}
        gpus, hours = int(gpus), float(hours)
        job_id = f"g{self.state.data['iteration']:03d}_{len(self.state.registry('gpu_jobs')) + 1:03d}"
        try:  # so the AMR sees /ws/jobs/<id>/ right away; created without following any planted symlink
            os.close(wsfs.open_dir(self.ws_dir, f"jobs/{job_id}", create=True))
        except OSError:
            pass
        sbatch_path = os.path.join(self._private_dir(job_id), "job.sbatch")
        with open(sbatch_path, "w") as f:
            f.write(self._sbatch_text(job_id, container, gpus, hours))
        if self.alloc_mode:
            gtype = str(gpu_type).lower() if gpu_type else None
            self.pool.enqueue_gpu_job(job_id, sbatch_path, os.path.join(self._private_dir(job_id), "slurm.out"), None,
                                      gpus, gtype)
            slurm_id, extra = None, ({"pool": True, "gpu_type": gtype} if gtype else {"pool": True})
            hours = None
        elif self.pool is not None and self.pool.accepts(gpus, hours):
            self.pool.enqueue_gpu_job(job_id, sbatch_path, os.path.join(self._private_dir(job_id), "slurm.out"), hours,
                                      gpus)
            slurm_id, extra = None, {"pool": True}
        else:
            try:
                slurm_id = self.sched.submit(sbatch_path)
            except Exception as e:
                return {"error": f"sbatch failed: {e}"}
            extra = {}
        self.state.update_registry("gpu_jobs", job_id, {
            "slurm_id": slurm_id, "gpus": gpus, "hours": hours, "state": "submitted",
            "script": container, "charged": False, "elapsed_h": 0.0,
            "iteration": self.state.data["iteration"], **extra})
        if self.logger:
            self.logger.gpu(action="submit", job=job_id, slurm_id=slurm_id, gpus=gpus, hours=hours, script=container,
                            **extra)
        if self.alloc_mode:
            out = {"job_id": job_id, "gpus": gpus, "log": f"/ws/jobs/{job_id}/log.txt",
                   "note": "queued for your next free allocation with enough GPUs (gpu_list)"}
            sizes = [int(a["gpus"]) for a in self.state.registry("allocations").values()
                     if a.get("state") in ("queued", "running")]
            if not any(s >= gpus for s in sizes):
                out["note"] = (f"you hold no allocation with {gpus} or more GPUs (queued or running); this job waits "
                               "until you request one (gpu_request)")
            return out
        return {"job_id": job_id, "gpus": gpus, "hours": hours, "log": f"/ws/jobs/{job_id}/log.txt"}

    def job_status(self, job_id: str) -> dict:
        j = self.state.registry("gpu_jobs").get(job_id)
        if not j:
            return {"error": f"unknown job {job_id}"}
        if self.alloc_mode:
            out = {"job_id": job_id, "state": j.get("state"), "gpus": j.get("gpus"),
                   "elapsed_h": round(j.get("elapsed_h", 0.0), 3), "allocation": self.pool.allocation_of(job_id)}
            if j.get("state") == "NODE_FAIL" and j.get("alloc_end"):   # not a node failure: say what ended it
                out.update(state="ALLOCATION_ENDED", detail=f"stopped because {j['alloc_end']}")
            return out
        return {"job_id": job_id, "state": j.get("state"), "gpus": j.get("gpus"), "hours": j.get("hours"),
                "elapsed_h": round(j.get("elapsed_h", 0.0), 3), "charged": j.get("charged", False)}

    def job_logs(self, job_id: str, tail: int = 200) -> dict:
        j = self.state.registry("gpu_jobs").get(job_id)
        if not j:
            return {"error": f"unknown job {job_id}"}
        try:  # a host-side read of an AMR-writable path: no symlinks, regular files only, tail only
            text = wsfs.read_text(self.ws_dir, f"jobs/{job_id}/log.txt", tail=2_000_000)
        except FileNotFoundError:
            return {"job_id": job_id, "log": "(no log yet)"}
        except OSError as e:
            return {"job_id": job_id, "error": f"cannot read /ws/jobs/{job_id}/log.txt: {e.strerror or e}"}
        return {"job_id": job_id, "log": "".join(text.splitlines(True)[-max(1, int(tail)):])}

    def job_cancel(self, job_id: str) -> dict:
        j = self.state.registry("gpu_jobs").get(job_id)
        if not j:
            return {"error": f"unknown job {job_id}"}
        try:
            self._cancel(job_id, j)
        except Exception as e:
            return {"error": f"scancel failed: {e}"}
        self.state.update_registry("gpu_jobs", job_id, {"state": "CANCELLED", "cancelled": True})
        if self.logger:
            self.logger.gpu(action="cancel", job=job_id, slurm_id=j["slurm_id"])
        return {"job_id": job_id, "state": "CANCELLED"}

    # --- accounting (called by a service) ----------------------------------
    def poll_and_account(self) -> None:
        with self._acct_lock:  # never charge a job twice
            self._poll_and_account()

    def uncharged_final(self) -> list:
        """Jobs that are over, or were cancelled by us (Slurm / the pool may still report them running for a while), but
        are not yet charged."""
        return [k for k, j in self.state.registry("gpu_jobs").items()
                if not j.get("charged") and (j.get("cancelled") or j.get("state") not in ("submitted", "PENDING", "RUNNING"))]

    def _poll_and_account(self) -> None:
        for job_id, j in self.state.registry("gpu_jobs").items():
            if j.get("charged"):  # a job_cancel'ed job is still polled until sacct reports it final, then charged
                continue
            try:
                st = self.pool.poll(job_id) if j.get("pool") else self.sched.poll(j["slurm_id"])
            except Exception:
                continue
            state, elapsed = st.get("state", "UNKNOWN"), float(st.get("elapsed_h", 0.0))
            if state == "UNKNOWN":  # sacct/squeue hiccup: keep the last known state (and its reservation)
                continue
            done = state == "COMPLETED" or state.startswith(BAD)
            upd = {"state": state, "elapsed_h": elapsed, **({"alloc_end": st["alloc_end"]} if st.get("alloc_end") else {})}
            if done and not j.get("charged"):
                hours = 0.0 if self.alloc_mode else float(j.get("gpus", 1)) * elapsed  # allocations: held time instead
                if hours:
                    self.budget.charge_gpu(hours, job_id=job_id)
                upd["charged"] = True
                upd["state"] = "done" if state == "COMPLETED" else state
                if self.logger:
                    self.logger.gpu(action="accounted", job=job_id, state=state, gpu_hours=hours)
            self.state.update_registry("gpu_jobs", job_id, upd)

    def cancel_all(self) -> None:
        for job_id, j in self.state.registry("gpu_jobs").items():
            if j.get("state") in ("submitted", "PENDING", "RUNNING"):
                try:
                    self._cancel(job_id, j)
                    self.state.update_registry("gpu_jobs", job_id, {"state": "CANCELLED", "cancelled": True})
                except Exception:
                    pass

    def _cancel(self, job_id: str, j: dict) -> None:
        if j.get("pool"):
            self.pool.cancel(job_id)
        else:
            self.sched.cancel(j["slurm_id"])


def _shq(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"
