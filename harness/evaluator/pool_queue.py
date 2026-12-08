"""On-disk task queue of the resident GPU pool. Host side only: `runs/<run>/pool/` is never bound
into any container. State = location: queue/ -> running/<worker>/ -> done/. Every move is one os.rename and every
rewrite is tmp + os.replace, so the brain's manager, several workers on other nodes and the evaluator launcher can
all act on the same directory (the DeepSeek file-queue RPC relies on the same NFS semantics).

File name: f"{queued_ms:013d}-{task_id}.json"; task ids never contain '-', so a relaunched eval task (same id,
newer timestamp) sorts after its stale copy and "newest name wins" on lookup.
hold/ (AMR-managed allocations, driver/alloc.py): the AMR's own FIFO queue; the manager moves a task from hold/ to
queue/ only when an allocation can take it. Workers never read hold/; for status a held task is PENDING.
"""
from __future__ import annotations

import glob
import json
import os
import time


def read_json(path: str):
    with open(path) as f:
        return json.load(f)


def write_json(path: str, obj) -> None:  # tmp + replace: readers on other nodes never see a partial file
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)

DIRS = ("queue", "running", "done", "workers", "hold")


def pool_dir_of_sub(sub_dir: str) -> str:
    """runs/<run>/submissions/<sid> -> runs/<run>/pool (Submissions.sub_root is run_dir/submissions)."""
    return os.path.normpath(os.path.join(os.path.abspath(sub_dir), "..", "..", "pool"))


def ensure(pool_dir: str) -> None:
    for d in DIRS:
        os.makedirs(os.path.join(pool_dir, d), exist_ok=True)


def task_name(task: dict) -> str:
    return f"{int(float(task['queued']) * 1000):013d}-{task['id']}.json"


def _id_of(name: str) -> str:
    return name.split("-", 1)[1][:-len(".json")]


def enqueue(pool_dir: str, task: dict, where: str = "queue") -> str:
    ensure(pool_dir)
    name = task_name(task)
    write_json(os.path.join(pool_dir, where, name), task)  # tmp + os.replace (common.write_json)
    return name


def release(pool_dir: str, name: str, **fields) -> dict | None:
    """hold/ -> queue/ with fields merged (the manager sets hours / queued). The queue copy is written first, so a
    status lookup always finds the task; None if it left hold/ meanwhile (cancelled)."""
    src = os.path.join(pool_dir, "hold", name)
    t = _load(src)
    if t is None:
        return None
    t.update(fields)
    write_json(os.path.join(pool_dir, "queue", name), t)
    try:
        os.unlink(src)
    except FileNotFoundError:  # cancelled in between: take the queued copy back out
        try:
            os.unlink(os.path.join(pool_dir, "queue", name))
        except FileNotFoundError:
            pass
        return None
    return t


def _load(path: str) -> dict | None:
    try:
        return read_json(path)
    except (OSError, ValueError):  # moved away meanwhile, or a half-written file
        return None


def list_queue(pool_dir: str, where: str = "queue") -> list[tuple[str, dict]]:
    out = []
    try:
        names = sorted(os.listdir(os.path.join(pool_dir, where)))
    except FileNotFoundError:
        return out
    for n in names:
        if n.endswith(".json"):
            t = _load(os.path.join(pool_dir, where, n))
            if t is not None:
                out.append((n, t))
    return out


def claim(pool_dir: str, worker: str, name: str) -> bool:
    """Move a queued task under running/<worker>/. Exactly one of several racing workers succeeds."""
    dst_dir = os.path.join(pool_dir, "running", worker)
    os.makedirs(dst_dir, exist_ok=True)
    try:
        os.rename(os.path.join(pool_dir, "queue", name), os.path.join(dst_dir, name))
        return True
    except FileNotFoundError:
        return False


def update_running(pool_dir: str, wid: str, name: str, **fields) -> dict:
    """Merge fields into running/<wid>/<name> (fields may include "worker": the record's own worker id)."""
    path = os.path.join(pool_dir, "running", wid, name)
    t = _load(path) or {}
    t.update(fields)
    write_json(path, t)
    return t


def finish(pool_dir: str, wid: str, name: str, **fields) -> dict:
    """Record the end state and move the task to done/."""
    t = update_running(pool_dir, wid, name, **fields)
    os.rename(os.path.join(pool_dir, "running", wid, name), os.path.join(pool_dir, "done", name))
    for suffix in (".cancel",):
        try:
            os.unlink(os.path.join(pool_dir, "running", wid, name + suffix))
        except FileNotFoundError:
            pass
    return t


def running_tasks(pool_dir: str, worker: str | None = None) -> dict[str, list[tuple[str, dict]]]:
    out: dict[str, list[tuple[str, dict]]] = {}
    root = os.path.join(pool_dir, "running")
    try:
        workers = [worker] if worker is not None else sorted(os.listdir(root))
    except FileNotFoundError:
        return out
    for w in workers:
        try:
            names = sorted(os.listdir(os.path.join(root, w)))
        except FileNotFoundError:
            continue
        for n in names:
            if n.endswith(".json"):
                t = _load(os.path.join(root, w, n))
                if t is not None:
                    out.setdefault(w, []).append((n, t))
    return out


def find(pool_dir: str, task_id: str):
    """(where, worker, name, task) of the NEWEST copy of task_id in hold/ queue/ running/ done/, or None."""
    best = None
    for where in ("hold", "queue", "running", "done"):
        pattern = os.path.join(pool_dir, where, "*", f"*-{task_id}.json") if where == "running" else \
            os.path.join(pool_dir, where, f"*-{task_id}.json")
        for p in glob.glob(pattern):
            name = os.path.basename(p)
            if _id_of(name) != task_id:
                continue
            worker = os.path.basename(os.path.dirname(p)) if where == "running" else None
            if best is None or name > best[2]:
                t = _load(p)
                if t is not None:
                    best = (where, worker, name, t)
    return best


def cancel(pool_dir: str, task_id: str, now: float | None = None) -> str | None:
    """Queued: move to done/ as CANCELLED (0 s). Running: leave a marker the worker honours within one tick."""
    now = time.time() if now is None else now
    hit = find(pool_dir, task_id)
    if hit is None or hit[0] == "done":
        return None
    where, worker, name, task = hit
    if where in ("queue", "hold"):
        try:
            os.rename(os.path.join(pool_dir, where, name), os.path.join(pool_dir, "done", name))
        except FileNotFoundError:  # a worker claimed it in between: fall through to the running case
            hit = find(pool_dir, task_id)
            if hit is None or hit[0] != "running":
                return None
            where, worker, name, task = hit
        else:
            task.update({"state": "CANCELLED", "started": now, "ended": now, "rc": None})
            write_json(os.path.join(pool_dir, "done", name), task)
            return "queued"
    open(os.path.join(pool_dir, "running", worker, name + ".cancel"), "w").close()
    return "running"


def cancel_requested(pool_dir: str, worker: str, name: str) -> bool:
    return os.path.exists(os.path.join(pool_dir, "running", worker, name + ".cancel"))


def cancel_sid(pool_dir: str, sid: str, now: float | None = None) -> int:
    """Cancel every queued or running task of a submission (relaunch hygiene)."""
    n = 0
    ids = set()
    for _, t in list_queue(pool_dir) + list_queue(pool_dir, "hold"):
        if t.get("sid") == sid:
            ids.add(t["id"])
    for _, lst in running_tasks(pool_dir).items():
        for _, t in lst:
            if t.get("sid") == sid:
                ids.add(t["id"])
    for tid in sorted(ids):
        if cancel(pool_dir, tid, now):
            n += 1
    return n


def shard_states(pool_dir: str, sid: str, shards: int) -> dict[str, str]:
    """k -> PENDING | RUNNING | <done state> | "" from the newest task per shard (status.py's slurm_states shape)."""
    out = {}
    for k in range(shards):
        hit = find(pool_dir, f"{sid}.k{k}")
        if hit is None:
            out[str(k)] = ""
        elif hit[0] in ("queue", "hold"):
            out[str(k)] = "PENDING"
        elif hit[0] == "running":
            out[str(k)] = "RUNNING"
        else:
            out[str(k)] = str(hit[3].get("state") or "UNKNOWN")
    return out


def workers(pool_dir: str) -> dict[str, dict]:
    """<jid>.json (manager-written) merged with <jid>.hb.json (worker-written heartbeat/phase)."""
    out: dict[str, dict] = {}
    root = os.path.join(pool_dir, "workers")
    try:
        names = sorted(os.listdir(root))
    except FileNotFoundError:
        return out
    for n in names:
        if n.endswith(".json") and not n.endswith(".hb.json"):
            d = _load(os.path.join(root, n))
            if d is not None:
                out[n[:-len(".json")]] = d
    for n in names:
        if n.endswith(".hb.json"):
            jid = n[:-len(".hb.json")]
            d = _load(os.path.join(root, n))
            if d is not None:
                out.setdefault(jid, {}).update(d)
    return out


def write_worker(pool_dir: str, jid: str, data: dict, hb: bool = False) -> None:
    ensure(pool_dir)
    write_json(os.path.join(pool_dir, "workers", f"{jid}{'.hb' if hb else ''}.json"), data)
