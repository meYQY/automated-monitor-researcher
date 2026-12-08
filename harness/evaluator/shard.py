"""Run one evaluator shard on a GPU node: model server container + one network-less container per trajectory.

    python3 shard.py --sub-dir SUBDIR --shard K [--server-dir D]
Reads SUBDIR/eval/params.json (written by launch.py). Writes SUBDIR/eval/shard_K.jsonl (per-trajectory results; never
shown to the AMR), SUBDIR/eval/logs/, and SUBDIR/eval/shard_K.done (or shard_K.failed).
--server-dir D (resident pool): the pool worker already runs this submission's model server from the
dir D it prepared with prepare_server(); the shard then only runs the trajectories against it.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback

from common import clean_env, eval_records, read_json, shard_of, write_json
from amr_eval.runner import admin, run_records, wait_ready
from amr_model.config import load_monitor_config

BASE_ENV = {"PYTHONPATH": "/opt/amr/lib:/opt/amr/eval", "AMR_MODEL_PATH": "/model", "HF_HUB_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false", "USER": "amr", "LOGNAME": "amr"}


_CONTAINERS = None
_NEUTRAL: dict = {}
_LOCK = threading.Lock()  # trajectories start from concurrent threads (run_records): load / cache once


def _containers():
    """driver/containers.py, loaded by path (the evaluator never imports driver/ as a package). Published only once
    fully executed: a half-loaded module seen by another thread lacked identity_files (live check)."""
    global _CONTAINERS
    with _LOCK:
        if _CONTAINERS is None:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "amr_driver_containers", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                      "driver", "containers.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _CONTAINERS = mod
        return _CONTAINERS


def neutral_sif(sif: str) -> str:
    """The image through a node-local symlink named sandbox.sif (APPTAINER_CONTAINER / SINGULARITY_CONTAINER show
    this path, not ours), one per image per process, as for the sandbox (driver/containers.py)."""
    c = _containers()
    with _LOCK:
        if sif not in _NEUTRAL or not os.path.lexists(_NEUTRAL[sif]):
            _NEUTRAL[sif] = c.neutral_sif(sif)
        return _NEUTRAL[sif]


def identity(work: str) -> list[str]:
    """The sandbox's identity (driver/containers.py) for a scoring container too (an earlier round: with
    --containall --no-home the monitor saw the host user in whoami, $HOME and /etc/passwd): user amr from bound
    passwd / group files, hostname sandbox, HOME /ws/home = a fresh dir inside this container's own work dir (also a
    writable cache home: fla imports tilelang, which creates its cache under $HOME), no init shim."""
    c = _containers()
    passwd, group = c.identity_files(os.path.join(work, ".id"))
    home = os.path.join(work, ".home")
    os.makedirs(home, exist_ok=True)
    return ["--no-init", "--uts", "--hostname", c.HOSTNAME, "--home", f"{home}:/ws/home",
            "-B", f"{passwd}:/etc/passwd:ro", "-B", f"{group}:/etc/group:ro"]


def container(p: dict, work: str, binds: list[str], gpu: bool, env: dict) -> list[str]:
    cmd = ["apptainer", "exec", "--containall", *identity(work), "--net", "--network", "none", "--workdir", work,
           "--pwd", "/"]  # else apptainer tries to chdir to the host cwd (and prints it)
    if gpu:
        cmd.append("--nv")
    for b in binds:
        cmd += ["-B", b]
    cmd += ["--env", ",".join(f"{k}={v}" for k, v in env.items())]
    return cmd + [neutral_sif(p["sif"])]


def server_paths(srv: str) -> dict:
    """Host-side dirs of a model server rooted at srv: the read-only package copy, the socket dir (bound into every
    trajectory container), the admin dir (0700, never bound into a trajectory container) and the server's work dir."""
    return {"pkg": os.path.join(srv, "monitor"), "sockdir": os.path.join(srv, "sock"),
            "admindir": os.path.join(srv, "admin"), "swork": os.path.join(srv, "server_work")}


def prepare_server(sub: str, srv: str) -> dict:
    """Private, read-only copy of the package plus the socket dirs under srv (node-local)."""
    s = server_paths(srv)
    shutil.copytree(os.path.join(sub, "method", "monitor"), s["pkg"], symlinks=True)
    subprocess.run(["chmod", "-R", "a-w", s["pkg"]], check=False)
    os.makedirs(s["sockdir"])
    os.makedirs(s["admindir"])
    os.chmod(s["admindir"], 0o700)
    os.makedirs(s["swork"])
    return s


def ro_binds(p: dict, pkg: str) -> list[str]:
    return [f"{pkg}:/monitor:ro", f"{p['model']}:/model:ro", f"{p['lib']}:/opt/amr/lib:ro", f"{p['eval']}:/opt/amr/eval:ro"]


def server_cmd(p: dict, s: dict) -> list[str]:
    """The model server container command (GPU; sockets at /run/amr, admin socket at /run/amr_admin)."""
    return container(p, s["swork"], ro_binds(p, s["pkg"]) + [f"{s['sockdir']}:/run/amr", f"{s['admindir']}:/run/amr_admin"],
                     True, dict(BASE_ENV, VLLM_CACHE_ROOT="/run/amr_admin/vllm_cache")) + [
        "python3", "-m", "amr_model.server", "--socket", "/run/amr/model.sock", "--admin-socket",
        "/run/amr_admin/admin.sock", "--monitor-dir", "/monitor", "--vllm-log", "/run/amr_admin/vllm.log"]


def trajectory_cmd(p: dict, s: dict, work: str, entry: str) -> list[str]:
    """One network-less trajectory container (no GPU), talking to the server over /run/amr/model.sock."""
    env = dict(BASE_ENV, AMR_MODEL_SOCKET="/run/amr/model.sock", AMR_WALL_CAP_S=str(p["wall_cap_s"]))
    return container(p, work, ro_binds(p, s["pkg"]) + [f"{s['sockdir']}:/run/amr"], False, env) + \
        ["bash", "-c", f"cd /monitor && {entry}"]


def _healthy(admin_sock: str) -> bool:
    try:
        return bool(admin(admin_sock, "GET", "/health").get("ok"))
    except OSError:
        return False


# --- resuming a part: a relaunched part keeps the rows it already scored ----------------------------------
# launch.relaunch_parts keeps shard_K.jsonl and adds --resume. Every attempt of a part appends one line to
# shard_K.attempts when it starts ({attempt, started, gpu_type, wall_cap_s, first_row}) and one when it fails
# ({attempt, ended, outcome, server_alive}); rows are appended in order, so row i belongs to the last attempt whose
# first_row <= i. Rows are complete JSON lines (run_records writes each when its trajectory ends), so a trajectory cut off
# by a kill is simply missing and is scored again. (No .jsonl suffix: readers glob shard_*.jsonl for rows.)

def _read_jsonl(path: str) -> list[dict]:
    out = []
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:   # a line cut off by a kill
                    pass
    return out


def resume_rows(out_path: str, att_path: str, part_ids: set) -> list[dict]:
    """The rows of earlier attempts this attempt keeps, each with the gpu_type / wall_cap_s it was scored under: rows of
    this part's trajectories, once each, never a harness error, and none with an error or timeout from an attempt whose
    model server died (those may be ours)."""
    att = _read_jsonl(att_path)
    starts = sorted((a for a in att if "first_row" in a), key=lambda a: a["first_row"])
    dead = {a.get("attempt") for a in att if a.get("outcome") and a.get("server_alive") is False}
    kept, seen = [], set()
    for i, r in enumerate(_read_jsonl(out_path)):
        src = next((a for a in reversed(starts) if a["first_row"] <= i), None)
        if r.get("id") not in part_ids or r.get("id") in seen or r.get("harness_error"):
            continue
        if src is not None and src.get("attempt") in dead and (r.get("error") or r.get("timeout")):
            continue
        if src is not None:
            r.setdefault("gpu_type", src.get("gpu_type"))
            r.setdefault("wall_cap_s", src.get("wall_cap_s"))
        seen.add(r["id"])
        kept.append(r)
    return kept


def _rewrite(path: str, rows: list[dict]) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    os.replace(tmp, path)


def _append(path: str, obj: dict) -> None:
    with open(path, "a") as f:
        f.write(json.dumps(obj) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sub-dir", required=True)
    ap.add_argument("--shard", type=int, required=True)
    ap.add_argument("--server-dir", default=None, help="use the pool worker's running server prepared in this dir")
    # set by the allocation manager when a run scores on several GPU types (config scoring_gpu_types; qwen3.5-9b_in-domain from
    #): the type of the allocation this part runs on and that type's per-trajectory limit
    ap.add_argument("--gpu-type", default=None)
    ap.add_argument("--wall-cap-s", type=int, default=None)
    ap.add_argument("--resume", action="store_true", help="keep the rows earlier attempts of this part scored "
                    "(launch.relaunch_parts adds it); without it the part starts from scratch, as before")
    a = ap.parse_args()
    sub = os.path.abspath(a.sub_dir)
    ev = os.path.join(sub, "eval")
    p = read_json(os.path.join(ev, "params.json"))
    if a.wall_cap_s:   # this part's trajectory limit (params.json keeps the submission's default, scoring_gpu_type's)
        p["wall_cap_s"] = int(a.wall_cap_s)
    k = a.shard
    logs = os.path.join(ev, "logs", f"shard_{k}")
    os.makedirs(logs, exist_ok=True)
    out_path = os.path.join(ev, f"shard_{k}.jsonl")
    att_path = os.path.join(ev, f"shard_{k}.attempts")
    part = shard_of(eval_records(p["devval_dir"], p["subsets"]), k, p["shards"])
    kept = resume_rows(out_path, att_path, {r["id"] for r in part}) if a.resume else []
    if not a.resume and os.path.exists(att_path):
        os.remove(att_path)
    _rewrite(out_path, kept)
    attempt = 1 + sum(1 for x in _read_jsonl(att_path) if "first_row" in x)
    row_info = {"gpu_type": a.gpu_type, "wall_cap_s": int(p["wall_cap_s"])}
    _append(att_path, {"attempt": attempt, "started": time.time(), **row_info, "first_row": len(kept)})
    done_ids = {r["id"] for r in kept}
    recs = [r for r in part if r["id"] not in done_ids]
    node_tmp = tempfile.mkdtemp(prefix=f"amr-eval-{k}-", dir=os.environ.get("TMPDIR", "/tmp"))
    server = None
    alive = None
    try:
        t0 = time.time()
        if a.server_dir:  # the pool worker's warm server for this submission
            s = server_paths(a.server_dir)
            wait_ready(os.path.join(s["admindir"], "admin.sock"), timeout=120, proc=None)
        else:  # private, read-only copy of the package on node-local disk + our own server
            from launch import lora_refusal
            refused = lora_refusal(sub)
            if refused:   # the package's own fault: fatal for this submission, never relaunched
                write_json(os.path.join(ev, f"shard_{k}.failed"), {"fatal": True, "reason": refused, "error": refused})
                sys.exit(1)
            s = prepare_server(sub, node_tmp)
            server = subprocess.Popen(server_cmd(p, s), stdout=open(os.path.join(logs, "server.log"), "ab"),
                                      stderr=subprocess.STDOUT, env=clean_env(), start_new_session=True)
            wait_ready(os.path.join(s["admindir"], "admin.sock"), timeout=2400, proc=server)
        entry = load_monitor_config(s["pkg"])["entry"]
        print(f"[shard {k}] server ready after {time.time() - t0:.0f}s; {len(recs)} trajectories"
              + (f" ({len(kept)} kept from earlier attempts)" if kept else ""), flush=True)

        def argv_for(i: int) -> list[str]:
            work = tempfile.mkdtemp(prefix="t", dir=node_tmp)  # fresh /tmp per trajectory
            return trajectory_cmd(p, s, work, entry)

        res = run_records(recs, [], None, clean_env(), os.path.join(s["admindir"], "admin.sock"), p["token_cap"],
                          p["wall_cap_s"], p["concurrency"], os.path.join(logs, "stderr"), out_path,
                          session_env=("APPTAINERENV_AMR_SESSION",), argv_for=argv_for,
                          cap_env=("APPTAINERENV_AMR_TOKEN_CAP",))
        bad = [r["id"] for r in res if r.get("harness_error")]
        alive = server.poll() is None if server is not None else _healthy(os.path.join(s["admindir"], "admin.sock"))
        if bad or not alive:  # our fault, not the submission's: fail the shard so it is relaunched
            raise RuntimeError(f"harness errors on {len(bad)} trajectories (server alive: {alive}): {bad[:5]}")
        rows = _read_jsonl(out_path)   # this attempt's rows carry the type and limit they were scored under
        for r in rows[len(kept):]:
            r.update(row_info)
        _rewrite(out_path, rows)
        write_json(os.path.join(ev, f"shard_{k}.done"), {"n": len(part), "seconds": round(time.time() - t0, 1),
                                                         **({"gpu_type": a.gpu_type} if a.gpu_type else {}),
                                                         "wall_cap_s": int(p["wall_cap_s"]),
                                                         **({"resumed_rows": len(kept), "attempts": attempt}
                                                            if a.resume else {})})
    except Exception:
        tb = traceback.format_exc()
        print(tb, file=sys.stderr, flush=True)
        _append(att_path, {"attempt": attempt, "ended": time.time(), "outcome": "failed", "server_alive": alive})
        write_json(os.path.join(ev, f"shard_{k}.failed"), {"error": tb[-4000:]})
        sys.exit(1)
    finally:
        if server is not None and server.poll() is None:
            os.killpg(server.pid, 15)
            try:
                server.wait(60)
            except subprocess.TimeoutExpired:
                os.killpg(server.pid, 9)
        if server is not None:
            try:  # keep the vLLM log for debugging (a pool worker's warm server keeps its own)
                shutil.copy(os.path.join(node_tmp, "admin", "vllm.log"), os.path.join(logs, "vllm.log"))
            except OSError:
                pass
        shutil.rmtree(node_tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
