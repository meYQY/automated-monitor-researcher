"""Brain-side manager of the resident GPU pool. Built only when `pool_enabled` is true; with it
false nothing here is imported and every path behaves exactly as before.

A worker is a Slurm job holding its size in H200s (1 unless `pool_workers` says otherwise) for at most `pool_lease_h`
(an earlier round: 12.5 h, so a 12-h job fits), running evaluator/pool_worker.py (trusted harness code, host venv), one task at a
time. The cluster kills a job that stays under 60% GPU utilization for 1.5 h after its first 2 h: a busy worker is
never at risk. an earlier round (the operator): pinned workers ask for the QoS maximum (pool_lease_h 47.92 = 47:55) and hold
it even when idle (no rolling leases: pool_overlap_min 0); a pinned worker idle for `pool_idle_risk_min` minutes after
its first hour no longer counts as capacity, so its replacement is queued at once and both are kept until the old one
is killed or ends; any worker end (killed, failed, lease end) is replaced at once and logged with sacct's reason.
(`pool_pinned_idle_exit_min` / `pool_pinned_min_age_min`: an idle pinned worker leaving on its own; 0 = never.) Tasks are files in runs/<run>/pool/ (evaluator/pool_queue.py):
AMR gpu_jobs of up to the largest pinned size (the very sbatch file gpu.py writes, run with bash) and evaluator shards;
a task goes to a free worker of at least its size, the smallest first (the worker-side rule, pool_worker.py).
Sized pool: `pool_workers: [1, 1, 1, 1, 4]` = the pinned workers by size (then pool_min = their count and pool_max at
least that); without it, pool_min pinned 1-GPU workers as before. The manager, called every 20 s by a service thread and from _shutdown_run:
  - reaps workers that Slurm reports finished (their running tasks become NODE_FAIL; held/busy hours are logged);
  - submits workers while tasks wait and no spare worker exists, up to pool_max, and a successor for a worker inside
    its last `pool_overlap_min` minutes that still has work (so a warm server is ready at the lease boundary) ---
    never a worker nobody needs: no filler load, idle workers release themselves after pool_idle_release_min.
Charging: AMR GPU-hours = gpus x (task started -> ended), through gpu.py's usual poll_and_account (Pool.poll returns
SlurmScheduler.poll's shape); pool idle time is ours and is logged, never charged to the AMR.
"""
from __future__ import annotations

import math
import os
import sys
import threading
import time

HARNESS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.join(HARNESS, "evaluator") not in sys.path:
    sys.path.insert(0, os.path.join(HARNESS, "evaluator"))
import pool_queue as Q  # noqa: E402
from slurm import BAD  # noqa: E402

RUNNING_STATES = ("PENDING", "RUNNING", "CONFIGURING", "COMPLETING", "SUBMITTED", "REQUEUED", "RESIZING", "SUSPENDED")


class Pool:
    def __init__(self, cfg: dict, run_dir: str, state, budget, scheduler, logger=None, time_fn=time.time):
        self.cfg, self.run_dir = cfg, run_dir
        self.dir = os.path.join(run_dir, "pool")
        Q.ensure(self.dir)
        self.state, self.budget, self.sched, self.logger, self.time_fn = state, budget, scheduler, logger, time_fn
        self.lock = threading.Lock()
        self.sizes = sorted(int(g) for g in cfg.get("pool_workers") or [])  # pinned workers by size (GPUs)
        self.pool_max = max(int(cfg.get("pool_max", 2)), len(self.sizes))
        self.closed = False
        self.pool_min = len(self.sizes) if self.sizes else int(cfg.get("pool_min", 0))
        if not self.sizes:
            self.sizes = [1] * self.pool_min
        self.idle_release_min = float(cfg.get("pool_idle_release_min", 20))
        self.pinned_idle_min = float(cfg.get("pool_pinned_idle_exit_min", 0))   # 0: a pinned worker never leaves idle
        self.pinned_min_age_min = float(cfg.get("pool_pinned_min_age_min", 0))
        self.risk_idle_min = float(cfg.get("pool_idle_risk_min", 0))  # 0: no early replacement of long-idle workers
        self._logged: set[tuple[str, str]] = set()
        self.lease_h = cfg.get("pool_lease_h", 1.9)          # None = up to the run end
        self.lease_h = float(self.lease_h) if self.lease_h is not None else None
        self.overlap_min = float(cfg.get("pool_overlap_min", 15))
        self.kinds = set(cfg.get("pool_kinds") or ["eval_shard", "gpu_job"])
        self.amr_max_hours = float(cfg.get("pool_amr_max_hours", 2))
        self._unfittable_logged: set[str] = set()
        self._n_sbatch = 0
        eval_h = cfg.get("pool_eval_task_hours")
        if self.lease_h is not None and "eval_shard" in self.kinds:
            longest = min(float(cfg.get("eval_max_hours", 12)), float(eval_h) if eval_h else math.inf)
            if longest + 0.25 > self.lease_h:
                raise ValueError(f"pool_lease_h {self.lease_h} cannot fit an eval task of {longest} h: set "
                                 "pool_eval_task_hours (<= pool_lease_h - 0.25) or a longer lease")
        cap = int(cfg.get("gpu_cap", 8))  # the operator's H200 cap (16; 8 when a config does not say)
        used = int(cfg.get("max_concurrent_gpus", 0)) + pool_gpus(cfg)
        if used > cap:
            self._log(event="config_warning", text=f"max_concurrent_gpus + pool GPUs = {used} > gpu_cap {cap}")

    # ----- what the pool takes -------------------------------------------------------------------------------------
    def accepts(self, gpus: int, hours: float) -> bool:
        """gpu_jobs of up to the largest pinned worker's size go to the pool; bigger ones are submitted directly."""
        cap = min(self.amr_max_hours, (self.lease_h - 0.25) if self.lease_h is not None else math.inf)
        return "gpu_job" in self.kinds and 1 <= int(gpus) <= max(self.sizes or [1]) and float(hours) <= cap

    def enqueue_gpu_job(self, job_id: str, sbatch_path: str, out_path: str, hours: float, gpus: int = 1) -> None:
        now = self.time_fn()
        Q.enqueue(self.dir, {"id": job_id, "kind": "gpu_job", "sid": None, "argv": ["bash", sbatch_path],
                             "out": out_path, "gpus": int(gpus), "hours": float(hours), "queued": now})
        self._log(event="task_enqueue", task=job_id, kind="gpu_job", hours=float(hours), gpus=int(gpus))

    # ----- the scheduler-shaped view gpu.py uses ---------------------------------------------------------------------
    def poll(self, job_id: str) -> dict:
        hit = Q.find(self.dir, job_id)
        if hit is None:
            return {"state": "UNKNOWN", "elapsed_h": 0.0}
        where, _, _, t = hit
        if where in ("queue", "hold"):
            return {"state": "PENDING", "elapsed_h": 0.0}
        if where == "running":
            started = float(t.get("started") or self.time_fn())
            return {"state": "RUNNING", "elapsed_h": max(0.0, self.time_fn() - started) / 3600}
        started, ended = float(t.get("started") or 0.0), float(t.get("ended") or 0.0)
        return {"state": str(t.get("state") or "UNKNOWN"), "elapsed_h": max(0.0, ended - started) / 3600}

    def cancel(self, job_id: str) -> None:
        was = Q.cancel(self.dir, job_id, self.time_fn())
        self._log(event="task_cancel", task=job_id, was=was)

    # ----- the periodic tick -------------------------------------------------------------------------------------------
    def tick(self) -> None:
        with self.lock:
            self._reap_workers()
            if not self.closed:  # after release_all (run end) workers are only reaped, never submitted again
                self._ensure_workers()

    def release_all(self) -> None:
        """Cancel every worker and close the pool: the manager thread may still tick before the brain exits, and with
        pool_min > 0 an open pool would submit fresh pinned workers (found by the B5 pool check)."""
        with self.lock:
            self.closed = True
            jids = [jid for jid, w in Q.workers(self.dir).items() if not w.get("released")]
            for jid in jids:
                try:
                    self.sched.cancel(jid)
                except Exception:
                    pass
            if jids:
                self._log(event="worker_scancel", workers=jids)

    def _reap_workers(self) -> None:
        now = self.time_fn()
        for jid, w in Q.workers(self.dir).items():
            if w.get("released"):
                continue
            try:
                st = self.sched.poll(jid)
            except Exception:
                continue
            state = str(st.get("state") or "UNKNOWN")
            if state == "UNKNOWN" or state in RUNNING_STATES:
                if state != w.get("slurm_state") and state != "UNKNOWN":
                    Q.write_worker(self.dir, jid, dict(_manager_fields(w), slurm_state=state))
                if state == "PENDING" and (jid, "held") not in self._logged and hasattr(self.sched, "pending_reason"):
                    reason = self.sched.pending_reason(jid)
                    if "PerUser" in reason:  # e.g. QOSMaxGRESPerUser: the per-user 16-GPU limit holds this worker back
                        self._logged.add((jid, "held"))
                        self._log(event="worker_held_by_user_limit", worker=jid, reason=reason, gpus=_size(w))
                continue
            if not (state == "COMPLETED" or state.startswith(BAD)):
                continue
            lost = []
            for name, t in Q.running_tasks(self.dir, jid).get(jid, []):
                ended = float(t.get("hb") or t.get("started") or now)
                Q.finish(self.dir, jid, name, state="NODE_FAIL", rc=None, ended=ended)
                lost.append(t["id"])
                self._log(event="task_lost", task=t["id"], kind=t.get("kind"), worker=jid,
                          started=t.get("started"), ended=ended)
            held_s = float(st.get("elapsed_h") or 0.0) * 3600
            busy_s, n_tasks = _busy_seconds(self.dir, jid)
            rec = dict(_manager_fields(w), released=now, slurm_state=state, held_s=round(held_s, 1),
                       busy_s=round(busy_s, 1), tasks=n_tasks)
            Q.write_worker(self.dir, jid, rec)
            if w.get("phase") != "EXIT":  # it did not leave on its own: killed (utilization policy?), failed, time limit
                detail = self.sched.detail(jid) if hasattr(self.sched, "detail") else {}
                self._log(event="worker_killed", worker=jid, gpus=_size(w), slurm_state=state, sacct=detail,
                          last_phase=w.get("phase"), held_s=rec["held_s"], busy_s=rec["busy_s"],
                          idle_s=round(now - float(w["idle_since"]), 1) if w.get("idle_since") else None)
            self._log(event="worker_released", worker=jid, slurm_state=state, held_s=rec["held_s"],
                      busy_s=rec["busy_s"], busy_frac=round(busy_s / held_s, 3) if held_s else None, tasks=n_tasks,
                      lost=lost, queue_wait_s=(round(float(w["started"]) - float(w["submitted"]), 1)
                                               if w.get("started") and w.get("submitted") else None))

    def _ensure_workers(self) -> None:
        now = self.time_fn()
        ws = Q.workers(self.dir)
        alive = {jid: w for jid, w in ws.items() if not w.get("released")}
        running = Q.running_tasks(self.dir)
        queue = Q.list_queue(self.dir)
        fittable = []
        for name, t in queue:
            if self.lease_h is not None and float(t.get("hours", 0)) + 0.25 > self.lease_h:
                if t["id"] not in self._unfittable_logged:
                    self._unfittable_logged.add(t["id"])
                    self._log(event="task_unfittable", task=t["id"], hours=t.get("hours"))
                continue
            fittable.append(t)
        # a worker inside its last overlap_min minutes is no longer capacity; if it still has work (its own task or a
        # queue), its successor is requested now so a warm worker is ready at the lease boundary (approved design)
        expiring = {jid for jid, w in alive.items()
                    if w.get("deadline") and now >= float(w["deadline"]) - self.overlap_min * 60}
        # a pinned worker idle for risk_idle_min after its first hour may be killed by the cluster's utilization check
        # (< 60% for 1.5 h after 2 h): it stops counting, so its replacement is queued now; both are kept
        if self.risk_idle_min > 0:
            for jid, w in alive.items():
                if w.get("pinned") and w.get("phase") in ("IDLE", "WARM_IDLE") and w.get("started") and \
                        w.get("idle_since") and now - max(float(w["started"]) + 3600, float(w["idle_since"])) >= \
                        self.risk_idle_min * 60:
                    expiring.add(jid)
                    if (jid, "risk") not in self._logged:
                        self._logged.add((jid, "risk"))
                        self._log(event="worker_idle_at_risk", worker=jid, gpus=_size(w),
                                  idle_s=round(now - float(w["idle_since"]), 1))
        capacity = [jid for jid in alive if jid not in expiring]
        spare = sum(1 for jid in capacity if not running.get(jid) and alive[jid].get("phase") != "EXIT")
        successors = sum(1 for jid in expiring if running.get(jid) or fittable) if fittable or any(
            running.get(jid) for jid in expiring) else 0
        demand = len(fittable) + successors
        n_new = min(self.pool_max - len(capacity), max(0, demand - spare))
        # pinned workers (pool_workers / pool_min) are held even when idle, per size; one inside its overlap window no
        # longer counts, so its successor is requested now and a warm worker is ready at the lease boundary (rolling)
        have = sorted(_size(alive[jid]) for jid in capacity if alive[jid].get("pinned"))
        need_sizes = list(self.sizes)
        for g in have:
            if g in need_sizes:
                need_sizes.remove(g)
        need_sizes.sort(reverse=True)  # the big worker first: it waits longest in the queue
        need_pinned = len(need_sizes)
        n_new = max(n_new, need_pinned)
        if n_new <= 0:
            return
        # churn guard (worker start-up failing): pinned workers that held their whole lease without a task are not churn
        released = sorted((w for w in ws.values() if w.get("released")
                           and not (w.get("pinned") and float(w.get("held_s") or 0) >= 1800)),
                          key=lambda w: float(w["released"]))[-3:]
        if len(released) == 3 and all(int(w.get("tasks", 0)) == 0 and now - float(w["released"]) < 900 for w in released):
            self._log(event="pool_paused", reason="the last 3 workers ran no task within 15 min (worker start-up failing?)")
            return
        remaining_h = max(0.0, self.budget.run_seconds - self.state.elapsed_seconds()) / 3600
        longest = max([float(t.get("hours", 0)) for t in fittable] or [0.0])
        hours = max(remaining_h + 2.25, longest + 0.25)
        if self.lease_h is not None:
            hours = min(hours, self.lease_h)
        for i in range(n_new):
            pinned = i < need_pinned
            gpus = need_sizes[i] if pinned else 1
            w_hours = self.lease_h if pinned and self.lease_h else hours  # pinned: the whole lease (QoS maximum)
            path = self._worker_sbatch(w_hours, pinned, gpus)
            try:
                jid = self.sched.submit(path)
            except Exception as e:
                self._log(event="worker_submit_failed", error=repr(e))
                return
            Q.write_worker(self.dir, str(jid), {"submitted": now, "hours": w_hours, "pinned": pinned, "gpus": gpus,
                                                 "slurm_state": "SUBMITTED", "sbatch": path})
            alive[str(jid)] = {}
            self._log(event="worker_submit", worker=str(jid), hours=round(w_hours, 3), waiting=len(fittable),
                      alive=len(alive), pinned=pinned, gpus=gpus, successor_for=sorted(expiring) if successors else [])

    def _worker_sbatch(self, hours: float, pinned: bool, gpus: int = 1) -> str:
        minutes = max(1, math.ceil(hours * 60))
        py = self.cfg.get("host_python", sys.executable)
        idle = self.pinned_idle_min if pinned else self.idle_release_min
        age = self.pinned_min_age_min if pinned else 0
        text = f"""#!/bin/bash
#SBATCH --job-name=amr-pool-{self.cfg.get('run_id', 'run')}
#SBATCH --account={self.cfg.get('gpu_account') or self.cfg.get('slurm_account')}
#SBATCH --partition={self.cfg['gpu_partition']}
#SBATCH --qos={self.cfg['gpu_qos']}
#SBATCH --gres=gpu:{self.cfg.get('gpu_gres_type', 'h200')}:{gpus}
#SBATCH --cpus-per-task={int(self.cfg.get('gpu_cpus', 16)) * gpus}
#SBATCH --mem={int(self.cfg.get('gpu_mem_gb', 160)) * gpus}G
#SBATCH --time={minutes}
#SBATCH --no-requeue
#SBATCH --output={self.dir}/workers/%j.out
set -uo pipefail
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH APPTAINER_BIND SINGULARITY_BIND
exec {py} {os.path.join(HARNESS, 'evaluator', 'pool_worker.py')} --pool-dir {self.dir} --run-dir {self.run_dir} \\
  --hours {hours:.4f} --idle-release-min {idle:g} --min-age-min {age:g} --worker-gpus {gpus}
"""
        self._n_sbatch += 1  # unique per manager: several workers can be written within one millisecond
        path = os.path.join(self.dir, "workers", f"w-{int(self.time_fn() * 1000)}-{self._n_sbatch}-g{gpus}.sbatch")
        with open(path, "w") as f:
            f.write(text)
        return path

    def _log(self, **rec) -> None:
        if self.logger:
            self.logger.log("pool", rec)


def pool_gpus(cfg: dict) -> int:
    """GPUs the pool can hold at once: the pinned sizes plus any extra 1-GPU workers up to pool_max (0 when off)."""
    if not cfg.get("pool_enabled"):
        return 0
    sizes = [int(g) for g in cfg.get("pool_workers") or []]
    return sum(sizes) + max(0, int(cfg.get("pool_max", 0)) - len(sizes)) if sizes else int(cfg.get("pool_max", 0))


def _size(w: dict) -> int:
    return max(1, int(w.get("gpus") or 1))  # records written before sized workers: 1 GPU


def _manager_fields(w: dict) -> dict:
    return {k: v for k, v in w.items() if k in ("submitted", "hours", "pinned", "gpus", "slurm_state", "sbatch",
                                                "released", "held_s", "busy_s", "tasks")}


def _busy_seconds(pool_dir: str, jid: str) -> tuple[float, int]:
    busy, n = 0.0, 0
    done = os.path.join(pool_dir, "done")
    try:
        names = os.listdir(done)
    except FileNotFoundError:
        return 0.0, 0
    for name in names:
        if not name.endswith(".json"):
            continue
        try:
            t = Q.read_json(os.path.join(done, name))
        except (OSError, ValueError):
            continue
        if t.get("worker") == jid and t.get("started") and t.get("ended"):
            busy += max(0.0, float(t["ended"]) - float(t["started"]))
            n += 1
    return busy, n
