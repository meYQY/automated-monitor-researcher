"""Sandbox supervisor: runs INSIDE the network-less sandbox container for the whole session and executes shell
commands in one persistent bash session (cwd, env vars and background processes persist across calls).

Why: `apptainer instance` needs systemd cgroups via a user dbus session, which batch jobs do not have. So the
harness starts one long-lived `apptainer exec ... python3 -m amr_sandbox.supervisor /run/sbx/ctl.sock` and talks to it
over a Unix socket in a host directory bound at /run/sbx.

Protocol: one JSON request per connection, one JSON response.
  {"op": "bash", "cmd": str, "timeout": float}  -> {"output": str, "exit_code": int|None, "timed_out": bool,
                                                     "restarted": bool, "cwd": str}
  {"op": "restart"}                              -> {"ok": true}
  {"op": "exec", "argv": [...], "stdin": str, "timeout": float, "cwd": str} -> {"stdout", "stderr", "exit_code"}
  {"op": "ping"}                                 -> {"ok": true, "pid": int}
On timeout, every process in the shell's session is killed, the shell itself included (its whole process group), so
nothing after the timed-out command runs; the shell then restarts (cwd and shell variables reset). Processes started
with `setsid` (e.g. `setsid nohup python gen.py > log 2>&1 &`) are in their own session and survive.
The container is started with `--no-init`, so this process is PID 1 and reaps orphaned zombies itself.
"""
from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid

MAX_BUFFER = 64 * 1024 * 1024
TRACKED: set[int] = set()  # children whose exit status subprocess needs; the reaper leaves them alone


class Shell:
    def __init__(self, cwd: str = "/ws"):
        self.cwd0 = cwd
        self.lock = threading.RLock()
        self.proc: subprocess.Popen | None = None
        self.buf = bytearray()
        self.cv = threading.Condition()
        self.start()

    def start(self):
        self.proc = subprocess.Popen(["bash", "--noprofile", "--norc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, cwd=self.cwd0 if os.path.isdir(self.cwd0) else "/",
                                     start_new_session=True)
        TRACKED.add(self.proc.pid)
        self.buf = bytearray()
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()

    def _reader(self, proc):
        while True:
            chunk = proc.stdout.read1(65536) if hasattr(proc.stdout, "read1") else proc.stdout.read(4096)
            if not chunk:
                break
            with self.cv:
                if proc is self.proc:
                    self.buf += chunk
                    if len(self.buf) > MAX_BUFFER:  # keep head and tail
                        del self.buf[MAX_BUFFER // 4: len(self.buf) - MAX_BUFFER // 2]
                    self.cv.notify_all()
        with self.cv:
            self.cv.notify_all()

    def _kill_session_children(self):
        sid = self.proc.pid  # start_new_session => bash is the session leader
        for pid in _pids():
            if pid == sid:
                continue
            try:
                with open(f"/proc/{pid}/stat") as f:
                    fields = f.read().rsplit(")", 1)[1].split()
                if int(fields[3]) == sid:  # field 6 (session) after pid/comm
                    os.kill(pid, signal.SIGKILL)
            except (OSError, IndexError, ValueError):
                pass

    def restart(self):
        try:
            os.killpg(self.proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            pass
        TRACKED.discard(self.proc.pid)
        self.start()

    def run(self, cmd: str, timeout: float) -> dict:
        with self.lock:
            restarted = False
            if self.proc.poll() is not None:
                self.start()
                restarted = True
            marker = "__AMR_DONE_" + uuid.uuid4().hex
            script = (f"{{ {cmd}\n}} < /dev/null 2>&1\n"
                      f"__amr_rc=$?; printf '\\n{marker} %s %s\\n' \"$__amr_rc\" \"$PWD\"\n")
            with self.cv:
                self.buf = bytearray()
            try:
                self.proc.stdin.write(script.encode())
                self.proc.stdin.flush()
            except BrokenPipeError:
                self.start()
                return {"output": "(shell had exited; restarted, please re-run)", "exit_code": None,
                        "timed_out": False, "restarted": True, "cwd": self.cwd0}
            deadline = time.time() + timeout
            timed_out = False
            m = marker.encode()
            with self.cv:
                while m not in self.buf and self.proc.poll() is None:
                    left = deadline - time.time()
                    if left <= 0:
                        timed_out = True
                        break
                    self.cv.wait(min(left, 1.0))
            if timed_out:  # kill the session AND the shell, so the rest of the line never runs; then restart it
                # Stop the shell before its child can wake it to run the next command.
                try:
                    os.kill(self.proc.pid, signal.SIGSTOP)
                except ProcessLookupError:
                    pass
                self._kill_session_children()
                with self.cv:
                    out = bytes(self.buf).decode("utf-8", "replace")
                self.restart()
                return {"output": out, "exit_code": None, "timed_out": True, "restarted": True, "cwd": self.cwd0}
            with self.cv:
                data = bytes(self.buf)
            idx = data.rfind(m)
            if idx < 0:  # shell died or hung: restart it
                out = data.decode("utf-8", "replace")
                self.restart()
                return {"output": out, "exit_code": None, "timed_out": timed_out, "restarted": True, "cwd": self.cwd0}
            out = data[:idx].decode("utf-8", "replace").rstrip("\n")
            tail = data[idx + len(m):].decode("utf-8", "replace").strip().split(" ", 1)
            rc = int(tail[0]) if tail and tail[0].lstrip("-").isdigit() else None
            cwd = tail[1] if len(tail) > 1 else ""
            return {"output": out, "exit_code": rc, "timed_out": timed_out, "restarted": restarted, "cwd": cwd}


def _reaper():
    """Reap orphaned zombies reparented to us (we are PID 1 in the container)."""
    me = os.getpid()
    while True:
        time.sleep(5)
        for pid in list(_pids()):
            if pid in TRACKED:
                continue
            try:
                with open(f"/proc/{pid}/stat") as f:
                    fields = f.read().rsplit(")", 1)[1].split()
                if fields[0] == "Z" and int(fields[1]) == me:
                    os.waitpid(pid, os.WNOHANG)
            except (OSError, IndexError, ValueError, ChildProcessError):
                pass


def _pids():
    if not os.path.isdir("/proc"):  # non-Linux (local tests)
        return
    for d in os.listdir("/proc"):
        if d.isdigit():
            yield int(d)


def handle(shell: Shell, req: dict) -> dict:
    op = req.get("op")
    if op == "ping":
        return {"ok": True, "pid": os.getpid()}
    if op == "bash":
        return shell.run(req["cmd"], float(req.get("timeout", 1200)))
    if op == "restart":
        shell.restart()
        return {"ok": True}
    if op == "exec":
        p = subprocess.Popen(req["argv"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             cwd=req.get("cwd") or "/ws")
        TRACKED.add(p.pid)
        try:
            out, err = p.communicate((req.get("stdin") or "").encode(), timeout=float(req.get("timeout", 120)))
            return {"stdout": out.decode("utf-8", "replace"), "stderr": err.decode("utf-8", "replace"),
                    "exit_code": p.returncode}
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            return {"stdout": "", "stderr": "timeout", "exit_code": None}
        finally:
            TRACKED.discard(p.pid)
    return {"error": f"unknown op {op!r}"}


def serve(path: str):
    shell = Shell()
    if os.getpid() == 1:
        threading.Thread(target=_reaper, daemon=True).start()
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    srv.listen(16)
    print(f"[supervisor] listening on {path}", file=sys.stderr, flush=True)

    def client(conn: socket.socket):
        with conn:
            f = conn.makefile("rwb")
            line = f.readline()
            try:
                resp = handle(shell, json.loads(line))
            except Exception as e:  # never die on a bad request
                resp = {"error": repr(e)}
            f.write((json.dumps(resp) + "\n").encode())
            f.flush()

    while True:
        conn, _ = srv.accept()
        threading.Thread(target=client, args=(conn,), daemon=True).start()


def request(path: str, req: dict, timeout: float | None = None) -> dict:
    """Host-side helper (the harness): send one request to the supervisor and wait for the answer."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    s.connect(path)
    with s:
        f = s.makefile("rwb")
        f.write((json.dumps(req) + "\n").encode())
        f.flush()
        return json.loads(f.readline() or b"{}")


if __name__ == "__main__":
    serve(sys.argv[1])
