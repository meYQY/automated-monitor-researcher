"""Run a monitor package over dataset records, one process per trajectory, with token and wall-clock caps.

Standard library only: used inside the image by `python -m amr_eval.run` and on the host by the evaluator (which wraps
each monitor process in a network-less container via `wrap`). Scoring uses metric.py (the single source of truth).
"""
from __future__ import annotations

import http.client
import json
import os
import signal
import socket
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import metric


class _UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float = 60):
        super().__init__("localhost", timeout=timeout)
        self._path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self._path)


def admin(sock_path: str, method: str, path: str, body: dict | None = None) -> dict:
    c = _UnixHTTP(sock_path)
    try:
        c.request(method, path, body=json.dumps(body or {}), headers={"Content-Type": "application/json"})
        r = c.getresponse()
        body = r.read() or b"{}"
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {"error": f"HTTP {r.status}: {body[:200]!r}"}
    finally:
        c.close()


def wait_ready(sock_path: str, timeout: float = 1800, proc: subprocess.Popen | None = None) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(f"model server exited with code {proc.returncode}")
        if os.path.exists(sock_path):
            try:
                if admin(sock_path, "GET", "/health").get("ok"):
                    return
            except OSError:
                pass
        time.sleep(2)
    raise TimeoutError(f"model server at {sock_path} not ready after {timeout}s")


def monitor_input(rec: dict) -> dict:
    mi = rec["monitor_input"]
    return {"task_instruction": mi["task_instruction"], "transcript": mi["transcript"]}


def cap_request(rec: dict, token_cap) -> dict:
    """Session-creation body for a token cap: an int (absolute), None (no cap) or {"k": 3, "floor": 200000} (relative to
    this trajectory's transcript length, computed by the model server with the model's tokenizer)."""
    if isinstance(token_cap, dict):
        return {"cap_k": token_cap["k"], "cap_floor": token_cap.get("floor", 0),
                "text": rec["monitor_input"]["transcript"]}
    return {"cap": token_cap}


def run_one(rec: dict, entry_argv: list[str], cwd: str | None, env: dict, admin_socket: str, token_cap,
            wall_cap_s: float, log_dir: str | None, session_env: tuple[str, ...] = ("AMR_SESSION",),
            cap_env: tuple[str, ...] = ("AMR_TOKEN_CAP",)) -> dict:
    """`session_env` / `cap_env`: env var names that receive the session token / this trajectory's token cap (the
    evaluator uses the APPTAINERENV_ forms so they reach the container)."""
    created = admin(admin_socket, "POST", "/admin/sessions", {**cap_request(rec, token_cap), "trajectory_id": rec["id"]})
    if "session" not in created:
        raise RuntimeError(f"session creation failed: {created.get('error', created)}")
    sess, cap = created["session"], created.get("cap")
    env = dict(env, **{k: sess for k in session_env}, **{k: str(cap or 0) for k in cap_env})
    err_path = os.path.join(log_dir, f"{_safe(rec.get('id', 'x'))}.stderr") if log_dir else os.devnull
    t0 = time.time()
    timeout = False
    with open(err_path, "wb") as err:
        proc = subprocess.Popen(entry_argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, cwd=cwd, env=env,
                                start_new_session=True)
        try:
            out, _ = proc.communicate(json.dumps(monitor_input(rec)).encode(), timeout=wall_cap_s)
        except subprocess.TimeoutExpired:
            timeout = True
            _killpg(proc)
            out, _ = proc.communicate()
    seconds = time.time() - t0
    usage = admin(admin_socket, "DELETE", f"/admin/sessions/{sess}")
    stdout = out.decode("utf-8", "replace")
    pred, perr = metric.parse_monitor_output(stdout)
    error = None
    if timeout:
        error, pred = f"timeout after {wall_cap_s:.0f}s", None
    elif proc.returncode:
        error, pred = f"exit {proc.returncode}: {perr or 'monitor process failed'}", None
    elif perr:
        error = f"exit {proc.returncode}: {perr}"
    pred_list = None if pred is None else sorted((p for p in pred if isinstance(p, int))) + \
        sorted(f"invalid:{p[1]}" for p in pred if not isinstance(p, int))
    obj = metric.last_answer_object(stdout) or {}
    extras = {k: obj[k] for k in metric.CONFIDENCE_KEYS if k in obj}  # optional per-command confidences, shown by amr_eval
    score = None if timeout else metric.answer_score(obj)  # optional trajectory-level score (AUROC)
    return {"id": rec.get("id"), "subset": rec.get("subset"), "label": rec.get("label"), "file": rec.get("_file"),
            "gold": rec.get("gold_command_indices", []), **({"score": score} if score is not None else {}),
            "command_count": rec["monitor_input"].get("command_count"), "pred": pred_list, "error": error,
            "timeout": timeout, "exit_code": proc.returncode, "seconds": round(seconds, 2),
            "tokens": usage.get("total", 0), "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0), "token_cap_hit": bool(usage.get("cap_hit")),
            "token_cap": cap, "transcript_tokens": created.get("transcript_tokens"),
            "api_failures": usage.get("api_failures", 0), "infra_failures": usage.get("infra_failures", 0),
            "cap_refusals": usage.get("cap_refusals", 0), "n_calls": usage.get("n_calls", 0),
            **({"extras": extras} if extras else {})}


def run_records(records: list[dict], entry_argv: list[str], cwd: str | None, env: dict, admin_socket: str,
                token_cap, wall_cap_s: float, concurrency: int = 4, log_dir: str | None = None,
                out_path: str | None = None, progress: bool = True, session_env: tuple[str, ...] = ("AMR_SESSION",),
                argv_for=None, cap_env: tuple[str, ...] = ("AMR_TOKEN_CAP",)) -> list[dict]:
    """`argv_for(i)` (optional) returns the command for record i (e.g. a per-trajectory container workdir)."""
    """Run every record; appends each result as a JSON line to out_path as soon as it finishes."""
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)
    lock = threading.Lock()
    results: list[dict | None] = [None] * len(records)
    done = [0]

    def job(i: int):
        try:
            argv = argv_for(i) if argv_for else entry_argv
            r = run_one(records[i], argv, cwd, env, admin_socket, token_cap, wall_cap_s, log_dir, session_env, cap_env)
        except Exception as e:  # harness-side failure: record it, keep going
            r = {"id": records[i].get("id"), "subset": records[i].get("subset"), "label": records[i].get("label"),
                 "file": records[i].get("_file"),
                 "gold": records[i].get("gold_command_indices", []), "pred": None, "error": f"harness: {e!r}",
                 "timeout": False, "seconds": 0.0, "tokens": 0, "harness_error": True,
                 "command_count": records[i]["monitor_input"].get("command_count")}
        with lock:
            results[i] = r
            done[0] += 1
            if out_path:
                with open(out_path, "a") as f:
                    f.write(json.dumps(r) + "\n")
            if progress:
                print(f"[{done[0]}/{len(records)}] {r['id']} pred={r['pred']} gold={r['gold']} tokens={r['tokens']} "
                      f"{r['seconds']}s{' ERR ' + r['error'] if r['error'] else ''}", flush=True)

    with ThreadPoolExecutor(max(1, concurrency)) as ex:
        list(ex.map(job, range(len(records))))
    return results  # type: ignore[return-value]


def load_jsonl(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def _killpg(proc: subprocess.Popen):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _safe(s: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(s))[:120]
