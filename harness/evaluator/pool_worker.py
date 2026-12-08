"""Resident-pool worker: one Slurm job holding --worker-gpus H200s (default 1), serving tasks from runs/<run>/pool/, one task at a time.

    python3 pool_worker.py --pool-dir P --run-dir R --hours H --idle-release-min M [--min-age-min A] [--worker-id ID]
                           [--worker-gpus G]
Trusted harness code on the host (host venv). Loop: claim the oldest queued task that fits before the deadline and
needs at most G GPUs (queued shards of the submission whose model server is already warm first; a task smaller than
the worker only after it waited SMALLER_WAIT_S in the queue, so a free smaller worker takes it first), run it as a subprocess with exactly the
command the task carries (an AMR gpu_job = `bash <its job.sbatch>`, an eval shard = `shard.py ... --server-dir D`),
kill it at its hours or on a .cancel marker, record started/ended for charging, then sweep: kill the task's process
tree, confirm nvidia-smi shows no compute process on the GPU, delete its node-local tmp. A warm eval server is kept
only across shards of the SAME submission and is stopped before any other task is claimed, so no evaluator process
is alive on the GPU while an AMR task runs. Exits on idle (M min without a task, once it has been up --min-age-min:
the cluster polices only a job that stays under 60% GPU utilization for 1.5 h after its first 2 h, so a worker that
leaves after 45 idle minutes past its first hour is never an idle holder there), the run's DONE file, the deadline, a task it can
never fit once less than --leave-unfit-left-min is left (a queued task sized for a longer allocation is not a reason to
leave: an earlier round), SIGTERM, or a GPU that stays dirty (exit 3: Slurm frees the GPU, the manager re-acquires). A task needing
g < G GPUs sees the worker's first g devices (APPTAINERENV_CUDA_VISIBLE_DEVICES; the eval server sees device 0); the
GPU gate checks all G.
The worker never opens anything under /ws, never reads state.json and never charges anything.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pool_queue as Q  # noqa: E402
import shard  # noqa: E402
from common import clean_env, read_json  # noqa: E402
from amr_eval.runner import wait_ready  # noqa: E402

SAMPLE_S = 60.0
SMALLER_WAIT_S = 60.0  # a task needing fewer GPUs than this worker has waits this long for a smaller free worker
# A worker that sees a queued task it cannot fit leaves only when less than this is left. The dispatcher sizes a
# released task by the allocation it chose (alloc.py _dispatch: that allocation's time left - 10 min), so an idle
# worker with less time than that one sees a task meant for another and must stay; below this it cannot take even
# a minimum scoring slot (eval_min_part_slot_h 0.5 + margins) and leaving stops its charges (an earlier round: a
# 16-h worker with 14.5 h left left on a 15.3-h task sized for another allocation).
LEAVE_UNFIT_S = 45 * 60


def _nvidia_pids() -> list[int]:
    try:
        out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [int(x) for x in out.split() if x.strip().isdigit()]


def _nvidia_sample() -> dict:
    """Mean SM utilization and total memory over the job's GPUs (sm_max as well when there are several)."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=30).stdout.strip().splitlines()
        rows = [[int(x) for x in line.split(",")[:2]] for line in out if line.strip()]
        rec = {"sm_pct": round(sum(r[0] for r in rows) / len(rows)), "mem_mib": sum(r[1] for r in rows)}
        if len(rows) > 1:
            rec.update(sm_max=max(r[0] for r in rows), gpus_seen=len(rows))
        return rec
    except Exception:
        return {}


def _pkill(*args) -> int:
    try:
        return subprocess.run(["pkill", "-KILL", *args], capture_output=True, timeout=30).returncode
    except (OSError, subprocess.TimeoutExpired):
        return -1


class Worker:
    def __init__(self, pool_dir: str, run_dir: str, worker_id: str, hours: float, idle_release_s: float, *,
                 poll_s: float = 3.0, popen=subprocess.Popen, nvidia_pids=_nvidia_pids, nvidia_sample=_nvidia_sample,
                 clock=time.time, sleep=time.sleep, pkill=_pkill, log_dir: str | None = None, gpus: int = 1,
                 min_age_s: float = 0.0, gpu_type: str | None = None, leave_unfit_s: float = LEAVE_UNFIT_S):
        self.dir, self.run_dir, self.id, self.gpus = pool_dir, run_dir, str(worker_id), max(1, int(gpus))
        self.leave_unfit_s = float(leave_unfit_s)
        self.gpu_type = gpu_type  # a task pinned to another GPU type (task "gpu_type") is not this worker's
        self.hours, self.idle_release_s, self.poll_s = float(hours), float(idle_release_s), poll_s
        self.min_age_s = float(min_age_s)
        self.popen, self.nvidia_pids, self.nvidia_sample, self.clock, self.sleep, self.pkill = \
            popen, nvidia_pids, nvidia_sample, clock, sleep, pkill
        self.log_path = os.path.join(log_dir or os.path.join(run_dir, "logs"), f"pool_{self.id}.jsonl")
        self.tmp = None
        self.started = self.deadline = None
        self.warm = None            # {"sid", "srv", "proc", "served", "started"}
        self.stop_flag = False
        self.cannot_fit = False
        self.busy_s = 0.0
        self.n_tasks = 0
        self._last_sample = 0.0
        self.idle_since = None      # in the heartbeat: the manager requests a replacement for a long-idle pinned worker
        self._dirty = False
        self.gate_timeout_s = 60.0

    # ----- lifecycle -------------------------------------------------------------------------------------------------
    def start(self) -> bool:
        self.tmp = tempfile.mkdtemp(dir=os.environ.get("TMPDIR", "/tmp"))  # neutral name: no "pool", no job id
        self.started = self.clock()
        self.deadline = self.started + self.hours * 3600
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        if not self.gpu_gate(timeout=min(30.0, self.gate_timeout_s)):
            self._log(event="worker_exit", reason="startup_failed", detail="GPU busy at start")
            return False
        for name, t in Q.running_tasks(self.dir, self.id).get(self.id, []):  # a previous life of this job id
            Q.finish(self.dir, self.id, name, state="NODE_FAIL", rc=None, ended=float(t.get("hb") or t.get("started") or self.started))
        self._hb("IDLE")
        self._log(event="worker_start", node=socket.gethostname(), hours=self.hours, deadline=self.deadline,
                  idle_release_s=self.idle_release_s, min_age_s=self.min_age_s, gpus=self.gpus)
        return True

    def loop(self) -> int:
        idle_since = self.clock()
        while True:
            now = self.clock()
            if self.stop_flag:
                return self._exit("sigterm", 0)
            if os.path.exists(os.path.join(self.run_dir, "DONE")):
                return self._exit("run_done", 0)
            if now >= self.deadline - 300:
                return self._exit("deadline", 0)
            pick = self.pick(Q.list_queue(self.dir))
            if pick is not None:
                outcome = self.run_task(*pick)
                if outcome == "dirty":
                    return self._exit("dirty_gpu", 3)
                idle_since = self.clock()
                continue
            if self.cannot_fit and self.deadline - now < self.leave_unfit_s:
                return self._exit("cannot_fit", 0)
            self.idle_since = idle_since
            if self.idle_release_s > 0 and now - idle_since >= self.idle_release_s and \
                    now - self.started >= self.min_age_s:
                return self._exit("idle", 0)
            self._tick_hb("WARM_IDLE" if self.warm else "IDLE")
            self.sleep(self.poll_s)

    def _exit(self, reason: str, rc: int) -> int:
        self.stop_warm(reason)
        self._hb("EXIT", exit_reason=reason)
        held = self.clock() - self.started
        self._log(event="worker_exit", reason=reason, rc=rc, held_s=round(held, 1), busy_s=round(self.busy_s, 1),
                  tasks=self.n_tasks)
        shutil.rmtree(self.tmp, ignore_errors=True)
        return rc

    # ----- choosing and running tasks ----------------------------------------------------------------------------------
    def fits(self, task: dict) -> bool:
        return float(task.get("hours", 0)) * 3600 + 300 <= self.deadline - self.clock()

    @staticmethod
    def task_gpus(task: dict) -> int:
        return max(1, int(task.get("gpus") or 1))

    def pick(self, tasks):
        self.cannot_fit = False
        mine = [(n, t) for n, t in tasks if self.task_gpus(t) <= self.gpus  # bigger than this worker: not ours
                and t.get("gpu_type") in (None, self.gpu_type)]  # pinned to another GPU type: not ours
        fitting = [(n, t) for n, t in mine if self.fits(t)]
        if mine and not fitting:
            self.cannot_fit = True
            return None
        if self.warm is not None:
            for n, t in fitting:
                if t.get("kind") == "eval_shard" and t.get("sid") == self.warm["sid"]:
                    return n, t
        now = self.clock()
        fitting = [(n, t) for n, t in fitting if self.task_gpus(t) == self.gpus
                   or now - float(t.get("queued") or 0) >= SMALLER_WAIT_S]
        return fitting[0] if fitting else None

    def run_task(self, name: str, task: dict) -> str:
        keep_warm = task.get("kind") == "eval_shard" and self.warm is not None and task.get("sid") == self.warm["sid"]
        if self.warm is not None and not keep_warm:
            self.stop_warm("next task")
        if not keep_warm and not self.gpu_gate():
            return "dirty"
        if not Q.claim(self.dir, self.id, name):
            return "lost_claim"
        task_tmp = tempfile.mkdtemp(dir=self.tmp)
        argv = list(task["argv"])
        state, rc, proc = "FAILED", None, None
        started = self.clock()
        Q.update_running(self.dir, self.id, name, worker=self.id, started=started, node=socket.gethostname(), hb=started)
        self._log(event="claim", task=task["id"], kind=task.get("kind"), sid=task.get("sid"), queued=task.get("queued"),
                  started=started, queue_delay_s=round(started - float(task.get("queued") or started), 1),
                  warm=keep_warm)
        try:
            if task.get("kind") == "eval_shard":
                argv += ["--server-dir", self.ensure_server(task)]
            os.makedirs(os.path.dirname(task["out"]), exist_ok=True)
            with open(task["out"], "ab") as out:
                proc = self.popen(argv, stdout=out, stderr=subprocess.STDOUT, cwd=task_tmp,
                                  env=clean_env({"TMPDIR": task_tmp, **self.devices_env(self.task_gpus(task))}),
                                  start_new_session=True)
            Q.update_running(self.dir, self.id, name, pid=proc.pid)
            limit = started + float(task.get("hours", 0)) * 3600
            while proc.poll() is None:
                now = self.clock()
                if self.stop_flag or Q.cancel_requested(self.dir, self.id, name):
                    self.kill_tree(proc, task_tmp, grace=5 if self.stop_flag else 15)
                    state = "CANCELLED"
                    break
                if now >= limit:
                    self.kill_tree(proc, task_tmp)
                    state = "TIMEOUT"
                    break
                self._tick_hb("BUSY", name=name, task=task["id"])
                self.sleep(self.poll_s)
            else:
                rc = proc.returncode
                state = "COMPLETED" if rc == 0 else "FAILED"
        except Exception as e:  # server start failed, popen failed, ...
            self._log(event="task_error", task=task["id"], error=repr(e)[:500])
            if proc is not None and proc.poll() is None:
                self.kill_tree(proc, task_tmp)
        ended = self.clock()
        Q.finish(self.dir, self.id, name, state=state, rc=rc, ended=ended, hb=ended)
        self.busy_s += ended - started
        self.n_tasks += 1
        self._log(event="task_end", task=task["id"], state=state, rc=rc, started=started, ended=ended,
                  wall_s=round(ended - started, 1))
        # the GPU gate runs only when no model server is deliberately kept warm (an eval shard's server stays for the
        # next shard of the same submission; it is stopped, and the gate run, before any other task is claimed)
        self.sweep(task, task_tmp, proc, gate=self.warm is None)
        return "dirty" if self._dirty else state

    def sweep(self, task: dict, task_tmp: str, proc, gate: bool) -> None:
        t0 = self.clock()
        hits = 0
        if proc is not None:
            hits += int(self.pkill("-s", str(proc.pid)) == 0)  # the task's session (its own process group tree)
        hits += int(self.pkill("-f", task_tmp) == 0)             # anything still naming its private tmp (containers)
        ok = self.gpu_gate() if gate else True
        after = self.nvidia_pids() if gate else []
        shutil.rmtree(task_tmp, ignore_errors=True)
        self._log(event="sweep", task=task["id"], pkill_hits=hits, gpu_pids_after=after, gate=ok,
                  seconds=round(self.clock() - t0, 1))
        if gate and not ok:
            self._dirty = True  # dirty GPU: the worker exits 3 and Slurm's epilog frees the GPU (loop, via run_task)

    # ----- the warm eval server ------------------------------------------------------------------------------------------
    def ensure_server(self, task: dict) -> str:
        if self.warm is not None and self.warm["sid"] == task["sid"] and self.warm["proc"].poll() is None:
            self.warm["served"] += 1
            return self.warm["srv"]
        if self.warm is not None:
            self.stop_warm("dead" if self.warm["proc"].poll() is not None else "other submission")
        sub = task["sub_dir"]
        p = read_json(os.path.join(sub, "eval", "params.json"))
        srv = tempfile.mkdtemp(dir=self.tmp)
        os.chmod(srv, 0o700)
        s = shard.prepare_server(sub, srv)
        t0 = self.clock()
        proc = self.popen(shard.server_cmd(p, s), stdout=open(os.path.join(srv, "server.log"), "ab"),
                          stderr=subprocess.STDOUT, env=clean_env(self.devices_env(1)), start_new_session=True)
        wait_ready(os.path.join(s["admindir"], "admin.sock"), timeout=2400, proc=proc)
        self.warm = {"sid": task["sid"], "srv": srv, "proc": proc, "served": 1, "started": self.clock()}
        self._log(event="server_start", sid=task["sid"], seconds=round(self.clock() - t0, 1))
        return srv

    def stop_warm(self, reason: str) -> None:
        if self.warm is None:
            return
        w, self.warm = self.warm, None
        proc = w["proc"]
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(60)
            except Exception:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        self.pkill("-f", w["srv"])
        try:  # keep the vLLM log next to the submission's shard logs
            shutil.copy(os.path.join(w["srv"], "admin", "vllm.log"),
                        os.path.join(self.run_dir, "logs", f"pool_{self.id}_vllm_{w['sid']}.log"))
        except OSError:
            pass
        shutil.rmtree(w["srv"], ignore_errors=True)
        self._log(event="server_stop", sid=w["sid"], reason=reason, served=w["served"],
                  alive_s=round(self.clock() - w["started"], 1))

    def devices_env(self, g: int) -> dict:
        """A task smaller than the worker sees the worker's first g devices (Slurm numbers the job's GPUs 0..G-1)."""
        if g >= self.gpus:
            return {}
        devs = ",".join(str(i) for i in range(g))
        return {"APPTAINERENV_CUDA_VISIBLE_DEVICES": devs, "CUDA_VISIBLE_DEVICES": devs}

    # ----- killing and the GPU gate ----------------------------------------------------------------------------------------
    def kill_tree(self, proc, task_tmp: str, grace: float = 15) -> None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except Exception:
            proc.terminate()
        t0 = self.clock()
        while proc.poll() is None and self.clock() - t0 < grace:
            self.sleep(min(1.0, self.poll_s))
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                proc.kill()
            try:
                proc.wait(30)
            except Exception:
                pass

    def gpu_gate(self, timeout: float | None = None) -> bool:
        timeout = self.gate_timeout_s if timeout is None else timeout
        t0 = self.clock()
        while True:
            if not self.nvidia_pids():
                return True
            if self.clock() - t0 >= timeout:
                return False
            self.sleep(min(5.0, self.poll_s))

    # ----- bookkeeping -------------------------------------------------------------------------------------------------------
    def _hb(self, phase: str, **extra) -> None:
        Q.write_worker(self.dir, self.id, {"started": self.started, "deadline": self.deadline, "hb": self.clock(),
                                           "phase": phase, "node": socket.gethostname(), "gpus": self.gpus,
                                           "idle_since": self.idle_since if phase in ("IDLE", "WARM_IDLE") else None,
                                           **extra},
                       hb=True)

    def _tick_hb(self, phase: str, name: str | None = None, task: str | None = None) -> None:
        now = self.clock()
        if now - self._last_sample < SAMPLE_S:
            return
        self._last_sample = now
        self._hb(phase)
        if name is not None:
            Q.update_running(self.dir, self.id, name, hb=now)
        self._log(event="sample", phase=phase.lower(), task=task, **self.nvidia_sample())

    def _log(self, **rec) -> None:
        rec = {"ts": round(self.clock(), 3), **rec}
        # the run's logs/ may be moved away under a live worker (an archived run: four workers died of it on
        #); a log line is never worth the worker
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "a") as f:
            f.write(json.dumps(rec) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool-dir", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--hours", type=float, required=True)
    ap.add_argument("--idle-release-min", type=float, default=20)
    ap.add_argument("--min-age-min", type=float, default=0, help="the idle exit applies only after this many minutes")
    ap.add_argument("--worker-id", default=os.environ.get("SLURM_JOB_ID") or str(os.getpid()))
    ap.add_argument("--worker-gpus", type=int, default=1, help="GPUs this worker's Slurm job holds")
    ap.add_argument("--gpu-type", default=None, help="their type (h200, a100): tasks pinned to another type are skipped")
    ap.add_argument("--leave-unfit-left-min", type=float, default=LEAVE_UNFIT_S / 60,
                    help="leave on a queued task that cannot fit only when less than this is left")
    a = ap.parse_args(argv)
    w = Worker(a.pool_dir, a.run_dir, a.worker_id, a.hours, a.idle_release_min * 60, gpus=a.worker_gpus,
               min_age_s=a.min_age_min * 60, gpu_type=a.gpu_type, leave_unfit_s=a.leave_unfit_left_min * 60)

    def on_term(*_):
        w.stop_flag = True
    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)
    if not w.start():
        return 3
    return w.loop()


if __name__ == "__main__":
    sys.exit(main())
