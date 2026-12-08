"""AMR-managed GPU allocations (config gpu_mode: allocations; briefing section 5 "GPUs", rule 4).

An allocation is one Slurm job holding `gpus` GPUs of one type (config gpu_types: H200 by default, A100 in an earlier round; each
type has its own account / partition / gres and a budget weight in H200-hours per GPU-hour) for at most `hours`, running
evaluator/pool_worker.py (trusted harness code, one task at a time, never leaving when idle). It exists only because
the AMR called gpu_request, or because it was handed over at launch (config start_allocations). The harness never
requests, renews or replaces one. Charging: weight x gpus x the allocation's RUNNING time (Slurm start -> end / now; a
handed-over one from the moment it was adopted), busy or idle, accrued into budget.charge_gpu every tick. When the
GPU budget is spent every allocation is released.

The AMR's queue: its gpu_jobs and the shards of its submissions wait in pool/hold/ (FIFO by queued time). The manager
moves a held task into the workers' queue (pool/queue/) only when one of the AMR's running allocations with at least
the task's GPUs is idle, with "hours" set so that every idle allocation that could take it can fit it (the smallest
remaining time among them minus 10 min; a scoring part gets min(its evaluator cap, that), at least
eval_min_part_slot_h, and records which one bound it in "slot_by"). Each task goes to the smallest idle
allocation that fits it; a larger one only when none of its size is idle and no held task needs that larger size, and
only then is "queued" backdated past the worker's smaller-task wait (_dispatch). A worker kills a task at its hours and leaves
when no queued task of its size fits its remaining time, so a task an idle worker cannot fit must never sit in the
queue (handed-over workers run the worker code they started with). A gpu_job therefore runs until it finishes or its
allocation ends.

Nothing the AMR sees names a partition, account, node, user or Slurm job id: allocations are a001, a002, ...
"""
from __future__ import annotations

import json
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

WAITING = ("PENDING", "CONFIGURING", "SUBMITTED", "REQUEUED", "SUSPENDED", "RESIZING")
MARGIN_S = 600          # a released task's hours stay this far inside the shortest remaining time it could meet
WORKER_WAIT_S = 60      # pool_worker.SMALLER_WAIT_S: a released task is backdated past it
FIT_SAFETY = 1.3        # eval_part_fit_rate: a part's measured need x this ...
FIT_WARM_H = 0.25       # ... plus the model server's start

# Slurm's pending reasons in plain words (nothing cluster-identifying)
REASONS = (("PerUser", "your own GPU limit on the cluster is reached"),
           ("Grp", "the cluster group quota is full"),
           ("Priority", "waiting for higher-priority jobs"),
           ("Resources", "waiting for free resources"),
           ("Dependency", "waiting for another job"),
           ("BeginTime", "not allowed to start yet"))


def plain_reason(slurm_reason: str) -> str:
    for key, text in REASONS:
        if key in (slurm_reason or ""):
            return text
    return "being scheduled" if slurm_reason in ("", "None") else "waiting in the cluster queue"


def gpu_types(cfg: dict) -> dict:
    """{name: spec} of the GPU types the AMR may request, the first being the default (config gpu_types). Without that
    key: one H200 type from the older keys (gpu_account / gpu_partition / gpu_qos / gpus_per_alloc), as in an earlier round.
    spec: weight (H200-hours charged per GPU-hour held), account, partition, qos, gres, max_gpus, cpus_per_gpu,
    mem_gb_per_gpu."""
    if cfg.get("gpu_types"):
        return {str(k).lower(): dict(v) for k, v in cfg["gpu_types"].items()}
    return {"h200": {"weight": 1.0, "account": cfg.get("gpu_account") or cfg.get("slurm_account"),
                     "partition": cfg.get("gpu_partition"), "qos": cfg.get("gpu_qos"), "gres": "h200",
                     "max_gpus": int(cfg.get("gpus_per_alloc", 4)), "cpus_per_gpu": 16, "mem_gb_per_gpu": 160}}


def scoring_types(cfg: dict) -> list[str]:
    """config scoring_gpu_types (qwen3.5-9b_in-domain, the operator): the GPU types a submission's
    scoring parts may run on, in order of preference (an idle allocation of the first type is used first). Empty
    without it: the parts keep scoring_gpu_type, their launch.py pin (every earlier run)."""
    return [str(x).lower() for x in cfg.get("scoring_gpu_types") or []]


def scoring_wall_cap_s(cfg: dict, gtype: str) -> int:
    """The per-trajectory limit of a scoring part on `gtype`: config scoring_wall_cap_min {type: minutes}, else
    wall_cap_min."""
    caps = {str(k).lower(): v for k, v in (cfg.get("scoring_wall_cap_min") or {}).items()}
    return int(round(float(caps.get(str(gtype).lower(), cfg["wall_cap_min"])) * 60))


def part_need_hours(cfg: dict, task: dict, gtype: str):
    """config eval_part_fit_rate (used by the Opus-researcher run): the hours a scoring part still needs on `gtype`,
    measured from the rows its earlier attempts scored (shard_K.jsonl; each row's seconds over the trajectory limit
    it ran under, scaled to gtype's): ceil(rows left / concurrency) x their mean x FIT_SAFETY + FIT_WARM_H, at most
    the part's own cap. None before any row is scored (a first attempt: only eval_min_part_slot_h applies)."""
    sub, k = task.get("sub_dir"), task.get("shard")
    if not sub or k is None:
        return None
    ev = os.path.join(sub, "eval")
    try:
        with open(os.path.join(ev, "params.json")) as f:
            p = json.load(f)
        n, shards, k = int(p["n_records"]), int(p["shards"]), int(k)
    except (OSError, ValueError, KeyError, TypeError):
        return None

    def lines(path):
        try:
            with open(path) as f:
                for line in f:
                    try:
                        yield json.loads(line)
                    except ValueError:   # a line cut off by a kill
                        continue
        except OSError:
            return
    starts = sorted((a for a in lines(os.path.join(ev, f"shard_{k}.attempts")) if "first_row" in a),
                    key=lambda a: a["first_row"])
    seen, norm = set(), []
    for i, r in enumerate(lines(os.path.join(ev, f"shard_{k}.jsonl"))):
        if not isinstance(r, dict) or r.get("id") in seen or r.get("harness_error"):
            continue
        seen.add(r.get("id"))
        src = next((a for a in reversed(starts) if a["first_row"] <= i), {})
        cap_s = r.get("wall_cap_s") or src.get("wall_cap_s") or p.get("wall_cap_s")
        if isinstance(r.get("seconds"), (int, float)) and cap_s:
            norm.append(float(r["seconds"]) / float(cap_s))
    if not norm:
        return None
    left = max(0, len(range(k, n, shards)) - len(seen))
    need = math.ceil(left / max(1, int(p.get("concurrency") or 1))) * (sum(norm) / len(norm)) * \
        scoring_wall_cap_s(cfg, gtype) / 3600 * FIT_SAFETY + FIT_WARM_H
    cap = task.get("cap_hours") or task.get("hours")
    return min(need, float(cap)) if cap else need


def _without(argv: list, flags: tuple) -> list:
    """argv without these "--flag value" pairs (a task released again gets them once)."""
    out, skip = [], False
    for x in argv:
        if skip:
            skip = False
        elif x in flags:
            skip = True
        else:
            out.append(x)
    return out


def default_gpu_type(cfg: dict) -> str:
    """config default_gpu_type, else h200 when configured, else the first type (YAML dumps may reorder keys)."""
    types = gpu_types(cfg)
    d = str(cfg.get("default_gpu_type") or ("h200" if "h200" in types else next(iter(types)))).lower()
    return d if d in types else next(iter(types))


def task_label(task_id: str) -> str:
    if ".k" in task_id:  # an evaluator shard: <sid>.k<k>
        sid, _, k = task_id.partition(".k")
        return f"scoring {sid} part {int(k) + 1}" if k.isdigit() else task_id
    return task_id


class Allocations:
    def __init__(self, cfg: dict, run_dir: str, state, budget, scheduler, logger=None, time_fn=time.time):
        self.cfg, self.run_dir = cfg, run_dir
        self.dir = os.path.join(run_dir, "pool")
        Q.ensure(self.dir)
        self.state, self.budget, self.sched, self.logger, self.time_fn = state, budget, scheduler, logger, time_fn
        self.lock = threading.RLock()
        self.gpus_per_alloc = int(cfg.get("gpus_per_alloc", 4))
        self.max_hours = float(cfg.get("max_alloc_hours", 47.9))
        self.gpu_cap = int(cfg.get("gpu_cap", 16))
        self.types = gpu_types(cfg)
        self.default_type = default_gpu_type(cfg)
        self.scoring_types = scoring_types(cfg)
        self.closed = False
        self._n_sbatch = 0

    # ----- the registry -------------------------------------------------------------------------------------------
    def _reg(self) -> dict:
        return self.state.registry("allocations")

    def _set(self, aid: str, **fields) -> None:
        self.state.update_registry("allocations", aid, fields)

    def held_gpus(self) -> int:
        return sum(int(a["gpus"]) for a in self._reg().values() if a.get("state") in ("queued", "running"))

    def _new_id(self) -> str:
        return f"a{len(self._reg()) + 1:03d}"

    # ----- the AMR's tools ----------------------------------------------------------------------------------------
    def _weight(self, a: dict) -> float:
        return float(a.get("weight", self.types.get(a.get("gpu_type") or self.default_type, {}).get("weight", 1.0)))

    def request(self, gpus, hours, gpu_type=None) -> dict:
        try:
            gpus, hours = int(gpus), float(hours)
        except (TypeError, ValueError):
            return {"error": "gpus must be an integer and hours a number"}
        gtype = str(gpu_type or self.default_type).lower()
        if gtype not in self.types:
            return {"error": f"gpu_type must be one of {', '.join(self.types)}"}
        spec = self.types[gtype]
        maxg = min(self.gpus_per_alloc, int(spec.get("max_gpus", self.gpus_per_alloc)))
        if not 1 <= gpus <= maxg:
            return {"error": f"gpus must be 1..{maxg}" + (f" for {gtype}" if len(self.types) > 1 else "")}
        if not 0 < hours <= self.max_hours:
            return {"error": f"hours must be in (0, {self.max_hours:g}]"}
        w = float(spec.get("weight", 1.0))
        with self.lock:
            if self.closed:
                return {"error": "the run is ending: no new allocations"}
            held = self.held_gpus()
            if held + gpus > self.gpu_cap:
                return {"error": f"at most {self.gpu_cap} GPUs requested or held at once: you hold {held} "
                                 "(queued allocations count); release one first (gpu_release)"}
            left = self.budget.gpu_remaining_hours()
            if w * gpus * hours > left + 1e-9:
                per = f" at {w:g} H200-hours per {gtype.upper()} hour" if w != 1.0 else ""
                return {"error": f"{gpus} GPUs x {hours:g} h = {w * gpus * hours:g} H200-hours{per} exceeds the "
                                 f"{left:.1f} H200-hours you have left"}
            aid = self._new_id()
            path = self._sbatch(gpus, hours, aid, gtype)
            try:
                jid = str(self.sched.submit(path))
            except Exception as e:
                self._log(event="alloc_submit_failed", alloc=aid, error=repr(e)[:300])
                return {"error": "the cluster refused the request; try again later"}
            self._set(aid, gpus=gpus, hours=hours, slurm_id=jid, state="queued", requested=self.time_fn(),
                      sbatch=path, charged_h=0.0, gpu_type=gtype, weight=w)
            self._log(event="alloc_request", alloc=aid, slurm_id=jid, gpus=gpus, hours=hours, gpu_type=gtype)
        return {"allocation": aid, "gpus": gpus, "gpu_type": gtype, "hours": hours, "state": "queued",
                "note": "check gpu_list() for its state, the cluster's reason and estimated start"}

    def release(self, aid: str) -> dict:
        with self.lock:
            a = self._reg().get(aid)
            if not a:
                return {"error": f"unknown allocation {aid}"}
            if a.get("state") == "ended":
                return {"error": f"{aid} has already ended ({a.get('end_reason')})"}
            self._set(aid, release_requested=self.time_fn(), release_reason=a.get("release_reason") or "released by you")
            try:
                self.sched.cancel(a["slurm_id"])
            except Exception:
                pass
            self._log(event="alloc_release", alloc=aid, slurm_id=a["slurm_id"])
        return {"allocation": aid, "state": "releasing", "note": "its running job (if any) is stopped"}

    def list(self) -> dict:
        now = self.time_fn()
        running = Q.running_tasks(self.dir)
        hb = Q.workers(self.dir)
        out = []
        for aid, a in sorted(self._reg().items()):
            row = {"allocation": aid, "gpus": a["gpus"], "gpu_type": a.get("gpu_type") or self.default_type,
                   "state": a.get("state")}
            if a.get("state") == "running":
                jid = a["slurm_id"]
                started = float(a.get("started") or now)
                row["running_for_h"] = round((now - started) / 3600, 2)
                row["time_left_h"] = round(max(0.0, self._deadline(a, hb.get(jid)) - now) / 3600, 2)
                cur = [t for _, t in running.get(jid, [])]
                row["current_job"] = task_label(cur[0]["id"]) if cur else None
                row["gpu_util_last_30min_pct"] = self.utilization(jid, now)
                if a.get("release_requested"):
                    row["note"] = "releasing"
            elif a.get("state") == "queued":
                row["hours"] = a["hours"]
                reason, est = "", ""
                try:
                    reason = self.sched.pending_reason(a["slurm_id"]) if hasattr(self.sched, "pending_reason") else ""
                    est = self.sched.est_start(a["slurm_id"]) if hasattr(self.sched, "est_start") else ""
                except Exception:
                    pass
                row["waiting_because"] = plain_reason(reason)
                row["estimated_start_utc"] = est or "unknown"
            else:
                row["ended_because"] = a.get("end_reason")
                if a.get("held_h") is not None:
                    row["held_h"] = round(float(a["held_h"]), 2)
            out.append(row)
        held = self.held_gpus()
        out = {"allocations": out, "gpus_requested_or_held": held, "gpu_cap": self.gpu_cap,
               "queued_jobs": [task_label(t["id"]) for _, t in Q.list_queue(self.dir, "hold")]}
        if len(self.types) > 1:
            out["gpu_types"] = {t: {"max_gpus": min(self.gpus_per_alloc, int(s.get("max_gpus", self.gpus_per_alloc))),
                                    "h200_hours_per_gpu_hour": float(s.get("weight", 1.0))} for t, s in self.types.items()}
        return out

    def utilization(self, jid: str, now: float, window_s: float = 1800) -> int | None:
        """Mean GPU utilization (%) of an allocation over the last 30 min, from its worker's one-a-minute samples
        (logs/pool_<jid>.jsonl under the run dir, or under a handed-over worker's own run dir)."""
        dirs = [os.path.join(self.run_dir, "logs")] + list(self.cfg.get("start_worker_log_dirs") or [])
        for d in dirs:
            path = os.path.join(d, f"pool_{jid}.jsonl")
            try:
                with open(path, "rb") as f:
                    f.seek(max(0, os.path.getsize(path) - 200_000))
                    lines = f.read().decode("utf-8", "replace").splitlines()
            except OSError:
                continue
            vals = []
            for line in lines:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if e.get("event") == "sample" and float(e.get("ts") or 0) >= now - window_s and "sm_pct" in e:
                    vals.append(float(e["sm_pct"]))
            return round(sum(vals) / len(vals)) if vals else None
        return None

    # ----- adoption at launch -----------------------------------------------------------------------------------------
    def adopt(self, items: list[dict]) -> None:
        """Allocations handed over at launch (config start_allocations: slurm_id, gpus, hours); charged from now. The
        first adoption also marks the switch in every shared log: a "<run>_start" event in this run's events and in
        each handed-over worker's own log (start_worker_log_dirs), and pool/<run>_start.json."""
        now = self.time_fn()
        with self.lock:
            known = {a["slurm_id"] for a in self._reg().values()}
            if items and not known:
                self._mark_start(items, now)
            for it in items or []:
                jid = str(it["slurm_id"])
                if jid in known:
                    continue
                aid = self._new_id()
                gtype = str(it.get("gpu_type") or self.default_type).lower()
                self._set(aid, gpus=int(it["gpus"]), hours=float(it["hours"]), slurm_id=jid, state="queued",
                          requested=now, charge_from=now, handed_over=True, charged_h=0.0, gpu_type=gtype,
                          weight=float(self.types.get(gtype, {}).get("weight", 1.0)))
                self._log(event="alloc_adopt", alloc=aid, slurm_id=jid, gpus=int(it["gpus"]))
            self.tick()

    def _mark_start(self, items: list[dict], now: float) -> None:
        run = str(self.cfg.get("run_id", "run"))
        rec = {"event": f"{run}_start", "run": run, "switch_time": now,
               "handed_over": [str(it["slurm_id"]) for it in items]}
        if self.logger:
            self.logger.event(kind=f"{run}_start", switch_time=now, handed_over=rec["handed_over"])
        with open(os.path.join(self.dir, f"{run}_start.json"), "w") as f:
            json.dump(rec, f, indent=1)
        for d in self.cfg.get("start_worker_log_dirs") or []:
            for jid in rec["handed_over"]:
                try:
                    with open(os.path.join(d, f"pool_{jid}.jsonl"), "a") as f:
                        f.write(json.dumps({"ts": round(now, 3), **rec}) + "\n")
                except OSError:
                    pass

    # ----- the periodic tick ----------------------------------------------------------------------------------------
    def tick(self) -> None:
        with self.lock:
            self._poll()
            if self.budget.gpu_charged_hours() >= self.budget.gpu_cap and not self.closed:
                self.release_all("the GPU budget is used up")
            if not self.closed:
                self._dispatch()

    def _poll(self) -> None:
        now = self.time_fn()
        for aid, a in self._reg().items():
            if a.get("state") == "ended":
                continue
            try:
                st = self.sched.poll(a["slurm_id"])
            except Exception:
                continue
            state = str(st.get("state") or "UNKNOWN")
            if state == "UNKNOWN" or state in WAITING:
                continue
            elapsed_s = float(st.get("elapsed_h") or 0.0) * 3600
            if state in ("RUNNING", "COMPLETING"):
                started = float(a.get("started") or (now - elapsed_s))
                if a.get("state") != "running":
                    self._set(aid, state="running", started=started)
                    self._log(event="alloc_running", alloc=aid, gpus=a["gpus"], waited_s=round(started - float(a["requested"]), 1))
                self._accrue(aid, a, started, now)
                continue
            if not (state == "COMPLETED" or state.startswith(BAD)):
                continue
            started = a.get("started")
            if started is None and elapsed_s > 0:
                started = now - elapsed_s
            end = (float(started) + elapsed_s) if started is not None else now
            if started is not None:
                self._accrue(aid, a, float(started), end)
            lost = []
            reason = self._why(a, state)
            why = f"its allocation {aid} ended: {reason}"   # shown with the job (job_status, scoring detail):
            for name, t in Q.running_tasks(self.dir, a["slurm_id"]).get(a["slurm_id"], []):
                Q.finish(self.dir, a["slurm_id"], name, state="NODE_FAIL", rc=None,
                         ended=float(t.get("hb") or t.get("started") or now), alloc_end=why)
                lost.append(t["id"])
            lost += self._killed_with(a, end, why)
            held_h = self._reg()[aid].get("charged_h", 0.0)
            self._set(aid, state="ended", ended=end, end_reason=reason,
                      held_h=held_h / max(1e-9, int(a["gpus"]) * self._weight(a)), slurm_state=state)
            notes = list(self.state.get("alloc_end_notes") or [])
            notes.append(f"{aid} ({a['gpus']} GPU{'s' if int(a['gpus']) > 1 else ''}) ended: {reason}"
                         + (f"; its job {', '.join(task_label(x) for x in lost)} was stopped" if lost else ""))
            self.state.set("alloc_end_notes", notes)
            self._log(event="alloc_ended", alloc=aid, slurm_state=state, reason=reason, lost=lost,
                      sacct=self.sched.detail(a["slurm_id"]) if hasattr(self.sched, "detail") else {})

    def _killed_with(self, a: dict, end: float, why: str = "") -> list[str]:
        """Tasks the worker itself stopped when the cluster ended its job (SIGTERM: recorded CANCELLED just before the
        end) that the AMR did not cancel: relabelled NODE_FAIL, so job_status and the end note say they were lost."""
        out = []
        jobs = self.state.registry("gpu_jobs")
        for name in os.listdir(os.path.join(self.dir, "done")):
            if not name.endswith(".json"):
                continue
            path = os.path.join(self.dir, "done", name)
            try:
                t = Q.read_json(path)
            except (OSError, ValueError):
                continue
            if t.get("worker") != a["slurm_id"] or t.get("state") != "CANCELLED" or \
                    abs(float(t.get("ended") or 0) - end) > 180 or jobs.get(t.get("id"), {}).get("cancelled"):
                continue
            t["state"] = "NODE_FAIL"
            if why:
                t["alloc_end"] = why
            Q.write_json(path, t)
            if t.get("id") in jobs:
                self.state.update_registry("gpu_jobs", t["id"], {"state": "NODE_FAIL", **({"alloc_end": why} if why else {})})
            out.append(t["id"])
        return out

    def _accrue(self, aid: str, a: dict, started: float, until: float) -> None:
        """Charge weight x gpus x held hours since max(start, charge_from), as it accrues (idempotent: charged_h is the
        total, in H200-hours)."""
        start = max(started, float(a.get("charge_from") or started))
        total = self._weight(a) * int(a["gpus"]) * max(0.0, until - start) / 3600
        delta = total - float(self._reg()[aid].get("charged_h") or 0.0)
        if delta > 1e-6:
            self.budget.charge_gpu(delta, job_id=aid)
            self._set(aid, charged_h=total)

    def _why(self, a: dict, state: str) -> str:
        if a.get("release_requested"):
            return str(a.get("release_reason") or "released by you") + ("" if a.get("started") else " (before it started)")
        hb = Q.workers(self.dir).get(a["slurm_id"], {})
        if state == "TIMEOUT" or hb.get("exit_reason") == "deadline":
            return "its time ran out"
        if state == "COMPLETED":
            return {"dirty_gpu": "its GPU failed the harness's cleanliness check after a job",
                    "run_done": "the run ended"}.get(str(hb.get("exit_reason")), "it stopped")
        if state.startswith("CANCELLED"):
            return "the cluster ended it (for example its GPU-utilization rule)"
        return "the cluster ended it (node or job failure)"

    def _deadline(self, a: dict, hb: dict | None) -> float:
        if hb and hb.get("deadline"):
            return float(hb["deadline"])
        return float(a.get("started") or self.time_fn()) + float(a["hours"]) * 3600

    # ----- dispatch: the AMR's queue -> idle allocations ---------------------------------------------------------------
    def _dispatch(self) -> None:
        """FIFO over the AMR's held tasks; each goes to the smallest idle allocation that fits it. A task is put on a
        LARGER allocation only when no idle allocation of its size exists and no held task that needs that larger size
        is waiting; only then is it backdated past the worker's smaller-task wait (otherwise a larger idle worker waits
        and the right-sized one claims it)."""
        held = Q.list_queue(self.dir, "hold")
        if not held:
            return
        now = self.time_fn()
        hb = Q.workers(self.dir)
        running = Q.running_tasks(self.dir)
        idle = {}
        for a in self._reg().values():
            jid = a["slurm_id"]
            w = hb.get(jid, {})
            # idle = no task in running/<worker>/ (the claim is one rename); the heartbeat lags up to a minute, so only
            # a worker that has started (it has a heartbeat) and has not exited counts
            if a.get("state") == "running" and not a.get("release_requested") and not running.get(jid) \
                    and w.get("phase") and w.get("phase") != "EXIT":
                idle[jid] = (int(a["gpus"]), self._deadline(a, w) - now, a.get("gpu_type") or self.default_type)

        def allowed(t, released=False):
            """The GPU types a task may run on, in order of preference (None: any). A task pinned to a GPU type
            (gpu_job gpu_type, a scoring part's launch pin) runs only on that type, except that a held scoring part
            may run on any of scoring_gpu_types (config, in order of preference); its release pins the chosen type."""
            if not released and self.scoring_types and t.get("kind") == "eval_shard" and \
                    str(t.get("gpu_type") or "").lower() in ("", *self.scoring_types):
                ex = {str(x).lower() for x in t.get("exclude_gpu_types") or []}   # failed there before (launch.py)
                return [x for x in self.scoring_types if x not in ex] or self.scoring_types
            return None if t.get("gpu_type") is None else [t.get("gpu_type")]

        def ok(t, size, gtype, released=False):
            types = allowed(t, released)
            return size >= max(1, int(t.get("gpus") or 1)) and (types is None or gtype in types)
        for _, t in Q.list_queue(self.dir):  # released, not yet claimed: the smallest idle allocation that fits is theirs
            fit = sorted((size, jid) for jid, (size, _, gt) in idle.items() if ok(t, size, gt, released=True))
            if fit:
                idle.pop(fit[0][1])
        waiting = [max(1, int(t.get("gpus") or 1)) for _, t in held]
        min_slot = float(self.cfg.get("eval_min_part_slot_h", 0.5))
        fit_rate = bool(self.cfg.get("eval_part_fit_rate"))

        def need(t, gt):
            """eval_part_fit_rate: a part that already scored rows waits for an allocation with the time it needs"""
            h = part_need_hours(self.cfg, t, gt) if fit_rate and t.get("kind") == "eval_shard" else None
            return 0.0 if h is None else h
        for i, (name, t) in enumerate(held):
            if not idle:
                return
            g = max(1, int(t.get("gpus") or 1))
            # a scoring part only goes where its minimum slot fits; the chosen allocation's own time sets the task's
            # hours (an earlier round fix: the minimum over ALL idle allocations let one about to end hold back every scoring
            # part and cut gpu_jobs short on long allocations; a worker never claims a task it cannot finish, see
            # pool_worker.fits, so a shorter idle allocation cannot take it)
            types = allowed(t)
            multi = t.get("kind") == "eval_shard" and types is not None and len(types) > 1
            pref = (lambda gt: types.index(gt)) if multi else (lambda gt: 0)   # noqa: E731
            cands = sorted((pref(gt), size, -left, jid) for jid, (size, left, gt) in idle.items() if ok(t, size, gt)
                           and (t.get("kind") != "eval_shard" or (left - MARGIN_S) / 3600 >= max(min_slot, need(t, gt))))
            if not cands:
                continue
            chosen = None
            for p in sorted({c[0] for c in cands}):  # by preference; one type: its smallest fit, as always
                _, size, _, jid = next(c for c in cands if c[0] == p)
                if size > g and any(g < x <= size for j, x in enumerate(waiting) if j != i):
                    continue  # keep the larger allocation for the held task that needs it
                chosen = (size, jid)
                break
            if chosen is None:
                continue
            size, jid = chosen
            hours = (idle[jid][1] - MARGIN_S) / 3600
            fields = {}
            if multi:  # the chosen type, pinned (the worker claims only its type), and that type's trajectory limit
                gt = idle[jid][2]
                cap_s, base_s = scoring_wall_cap_s(self.cfg, gt), int(round(float(self.cfg["wall_cap_min"]) * 60))
                fields.update(gpu_type=gt, argv=_without(list(t.get("argv") or []), ("--gpu-type", "--wall-cap-s"))
                              + ["--gpu-type", gt, "--wall-cap-s", str(cap_s)])
            if t.get("kind") == "eval_shard":  # its slot: the evaluator's cap unless the allocation ends sooner
                cap = float(t.get("cap_hours") or t.get("hours") or hours)
                if multi and cap_s > base_s:  # a slower type: launch.py's worst case scaled, never past eval_max_hours
                    cap = min(float(self.cfg.get("eval_max_hours", 12)), (cap - 0.5) * cap_s / base_s + 0.5)
                fields.update(cap_hours=cap, slot_by="evaluator" if cap <= hours else "allocation")
                hours = min(hours, cap)
                if hours < min_slot:
                    continue
            elif t.get("hours"):
                hours = min(hours, float(t["hours"]))
            if hours < 0.1:
                continue
            fields["hours"] = round(hours, 4)
            if size > g:  # no idle allocation of its size: the larger one takes it now
                fields["queued"] = min(float(t.get("queued") or now), now - WORKER_WAIT_S - 1)
            gtype = idle[jid][2]
            if Q.release(self.dir, name, **fields) is not None:
                idle.pop(jid)
                waiting[i] = 0
                self._log(event="task_release", task=t["id"], gpus=g, alloc_gpus=size, hours=round(hours, 3),
                          waited_s=round(now - float(t.get("queued") or now), 1),
                          **({"gpu_type": gtype, "wall_cap_s": cap_s} if multi else {}))

    # ----- the scheduler-shaped view gpu.py uses ------------------------------------------------------------------------
    def accepts(self, gpus: int, hours=None) -> bool:
        return 1 <= int(gpus) <= self.gpus_per_alloc

    def enqueue_gpu_job(self, job_id: str, sbatch_path: str, out_path: str, hours=None, gpus: int = 1,
                        gpu_type: str | None = None) -> None:
        Q.enqueue(self.dir, {"id": job_id, "kind": "gpu_job", "sid": None, "argv": ["bash", sbatch_path],
                             "out": out_path, "gpus": int(gpus), "hours": None, "queued": self.time_fn(),
                             "gpu_type": gpu_type}, "hold")
        self._log(event="task_enqueue", task=job_id, kind="gpu_job", gpus=int(gpus), gpu_type=gpu_type)

    def poll(self, job_id: str) -> dict:
        hit = Q.find(self.dir, job_id)
        if hit is None:
            return {"state": "UNKNOWN", "elapsed_h": 0.0}
        where, _, _, t = hit
        if where in ("queue", "hold"):
            return {"state": "PENDING", "elapsed_h": 0.0}
        if where == "running":
            return {"state": "RUNNING", "elapsed_h": max(0.0, self.time_fn() - float(t.get("started") or self.time_fn())) / 3600}
        started, ended = float(t.get("started") or 0.0), float(t.get("ended") or 0.0)
        return {"state": str(t.get("state") or "UNKNOWN"), "elapsed_h": max(0.0, ended - started) / 3600,
                **({"alloc_end": t["alloc_end"]} if t.get("alloc_end") else {})}

    def cancel(self, job_id: str) -> None:
        was = Q.cancel(self.dir, job_id, self.time_fn())
        self._log(event="task_cancel", task=job_id, was=was)

    def allocation_of(self, job_id: str) -> str | None:
        hit = Q.find(self.dir, job_id)
        jid = (hit[1] if hit and hit[0] == "running" else (hit[3].get("worker") if hit else None))
        for aid, a in self._reg().items():
            if a["slurm_id"] == jid:
                return aid
        return None

    def release_all(self, reason: str = "the run ended") -> None:
        with self.lock:
            self.closed = True
            for aid, a in self._reg().items():
                if a.get("state") in ("queued", "running") and not a.get("release_requested"):
                    self._set(aid, release_requested=self.time_fn(), release_reason=reason)
                    try:
                        self.sched.cancel(a["slurm_id"])
                    except Exception:
                        pass
            self._log(event="alloc_release_all", reason=reason)

    def take_end_notes(self) -> list[str]:
        notes = list(self.state.get("alloc_end_notes") or [])
        if notes:
            self.state.set("alloc_end_notes", [])
        return notes

    # ----- the allocation's Slurm job ---------------------------------------------------------------------------------
    def _sbatch(self, gpus: int, hours: float, aid: str, gtype: str | None = None) -> str:
        return write_sbatch(self.cfg, self.dir, self.run_dir, gpus, hours, aid, gtype or self.default_type,
                            stamp=f"{int(self.time_fn() * 1000)}-{self._next()}")

    def _next(self) -> int:
        self._n_sbatch += 1
        return self._n_sbatch

    def _log(self, **rec) -> None:
        if self.logger:
            self.logger.log("pool", rec)  # the Logger stamps the run id


def write_sbatch(cfg: dict, pool_dir: str, run_dir: str, gpus: int, hours: float, aid: str, gtype: str,
                 stamp: str) -> str:
    """The allocation's Slurm job: pool_worker.py on `gpus` GPUs of type `gtype` (gpu_types), one task at a time."""
    spec = gpu_types(cfg)[gtype]
    minutes = max(1, math.ceil(hours * 60))
    py = cfg.get("host_python", sys.executable)
    text = f"""#!/bin/bash
#SBATCH --job-name=amr-alloc-{cfg.get('run_id', 'run')}
#SBATCH --account={spec['account']}
#SBATCH --partition={spec['partition']}
#SBATCH --qos={spec['qos']}
#SBATCH --gres=gpu:{spec.get('gres', gtype)}:{gpus}
#SBATCH --cpus-per-task={int(spec.get('cpus_per_gpu', 16)) * gpus}
#SBATCH --mem={int(spec.get('mem_gb_per_gpu', 160)) * gpus}G
#SBATCH --time={minutes}
#SBATCH --no-requeue
#SBATCH --output={pool_dir}/workers/%j.out
set -uo pipefail
unset BASH_ENV APPTAINER_BINDPATH SINGULARITY_BINDPATH APPTAINER_BIND SINGULARITY_BIND
exec {py} {os.path.join(HARNESS, 'evaluator', 'pool_worker.py')} --pool-dir {pool_dir} --run-dir {run_dir} \\
  --hours {hours:.4f} --idle-release-min 0 --worker-gpus {gpus} --gpu-type {gtype}
"""
    os.makedirs(os.path.join(pool_dir, "workers"), exist_ok=True)
    path = os.path.join(pool_dir, "workers", f"{aid}-{stamp}.sbatch")
    with open(path, "w") as f:
        f.write(text)
    return path


_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}


def start_text(items: list[dict], sched, pool_dir: str = "", now: float = 0.0, typed: bool = False) -> str:
    """START_GPUS for the briefing: a plain count of the handed-over allocations by state and size, e.g. "two running
    1-GPU allocations and three queued ones: two of 1 GPU and one of 4 GPUs" (the briefing is shared by runs: no ages).
    With several GPU types configured (typed) or mixed types: each allocation with its size, type and hours, e.g. "one
    queued 1-GPU H200 allocation for 47.9 h and one queued 2-GPU H200 allocation for 24 h"."""

    def w(n: int) -> str:
        return _WORDS.get(n, str(n))
    run, queued = [], []
    types = {str(it.get("gpu_type") or "") for it in items}
    if typed or len(types) > 1:  # several GPU types: each allocation's size, type and hours
        out = []
        for it in items:
            st = str(sched.poll(str(it["slurm_id"])).get("state"))
            key = "running" if st in ("RUNNING", "COMPLETING") else "queued" if st in WAITING else None
            if key:
                h = float(it.get("hours") or 0)
                hours = f" for {h:g} h" if h else ""
                out.append(f"one {key} {int(it['gpus'])}-GPU {str(it.get('gpu_type') or 'h200').upper()} allocation{hours}")
        return " and ".join(out) or "none"
    for it in items:
        st = str(sched.poll(str(it["slurm_id"])).get("state"))
        if st in ("RUNNING", "COMPLETING"):
            run.append(int(it["gpus"]))
        elif st in WAITING:
            queued.append(int(it["gpus"]))

    def by_size(sizes: list[int]) -> str:
        return " and ".join(f"{w(sizes.count(g))} of {g} GPU{'s' if g > 1 else ''}" for g in sorted(set(sizes)))

    parts = []
    if run:
        n = len(run)
        parts.append(f"{w(n)} running {run[0]}-GPU allocation{'s' if n > 1 else ''}" if len(set(run)) == 1
                     else f"{w(n)} running allocations: {by_size(run)}")
    if queued:
        n = len(queued)
        parts.append(f"one queued {queued[0]}-GPU allocation" if n == 1
                     else f"{w(n)} queued {'ones' if run else 'allocations'}: {by_size(queued)}")
    return " and ".join(parts) if parts else "none"


def queue_start(cfg: dict, config_path: str, sched, now: float | None = None) -> list[dict]:
    """Submit the run's start allocations (config start_sizes: gpus, hours, optional gpu_type) as allocation jobs of
    this run's pool, and append them to the config as start_allocations (adopted at launch, charged from adoption).
    Each line is written right after its sbatch, so a failure part-way still records what was queued."""
    now = time.time() if now is None else now
    run_dir = os.path.join(cfg.get("root", "/path/to/amr"), "runs", str(cfg["run_id"]))
    pool = os.path.join(run_dir, "pool")
    Q.ensure(pool)
    os.makedirs(os.path.join(run_dir, "logs"), exist_ok=True)
    default = default_gpu_type(cfg)
    items = []
    with open(config_path, "a") as f:
        f.write(f"start_allocations:   # queued by alloc.py queue-start at {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(now))}\n")
        f.flush()
        for i, it in enumerate(cfg.get("start_sizes") or []):
            gtype = str(it.get("gpu_type") or default).lower()
            path = write_sbatch(cfg, pool, run_dir, int(it["gpus"]), float(it["hours"]), f"start{i + 1}", gtype,
                                stamp=str(int(now * 1000)))
            item = {"slurm_id": str(sched.submit(path)), "gpus": int(it["gpus"]), "hours": float(it["hours"]),
                    "gpu_type": gtype}
            f.write(f"  - {json.dumps(item)}\n")
            f.flush()
            items.append(item)
    return items


def main(argv=None) -> int:
    """`alloc.py start-text --config RUN/config.yaml`: append start_gpus_text (launch_run.sh, once per run).
    `alloc.py queue-start --config CONFIG`: queue the start_sizes allocations and append start_allocations (once)."""
    import argparse
    import yaml
    from slurm import SlurmScheduler
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["start-text", "queue-start"])
    ap.add_argument("--config", required=True)
    ap.add_argument("--dry", action="store_true", help="queue-start: print the start allocations' sbatch headers only")
    a = ap.parse_args(argv)
    cfg = yaml.safe_load(open(a.config))
    if a.cmd == "queue-start" and a.dry:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = os.path.join(cfg.get("root", "/path/to/amr"), "runs", str(cfg["run_id"]))
            for i, it in enumerate(cfg.get("start_sizes") or []):
                gtype = str(it.get("gpu_type") or default_gpu_type(cfg)).lower()
                path = write_sbatch(cfg, os.path.join(tmp, "pool"), run_dir, int(it["gpus"]), float(it["hours"]),
                                    f"start{i + 1}", gtype, stamp="dry")
                lines = [ln for ln in open(path).read().splitlines() if ln.startswith("#SBATCH --")
                         and not ln.startswith(("#SBATCH --output", "#SBATCH --job-name"))]
                print(f"would sbatch start allocation {i + 1}: {int(it['gpus'])} x {gtype} for {float(it['hours']):g} h:",
                      " ".join(ln[8:] for ln in lines))
        return 0
    if a.cmd == "queue-start":
        if cfg.get("start_allocations"):
            print("start_allocations already set:", json.dumps(cfg["start_allocations"]))
            return 0
        if not cfg.get("start_sizes"):
            print("no start_sizes in the config: nothing to queue")
            return 0
        for it in queue_start(cfg, a.config, SlurmScheduler()):
            print("queued start allocation:", json.dumps(it))
        return 0
    if cfg.get("start_gpus_text"):
        print("start_gpus_text already set:", cfg["start_gpus_text"])
        return 0
    run_dir = os.path.join(cfg.get("root", "/path/to/amr"), "runs", str(cfg["run_id"]))
    text = start_text(cfg.get("start_allocations") or [], SlurmScheduler(), typed=len(gpu_types(cfg)) > 1)
    with open(a.config, "a") as f:
        f.write(f"start_gpus_text: {json.dumps(text)}   # written by alloc.py start-text at launch\n")
    print("start_gpus_text:", text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
