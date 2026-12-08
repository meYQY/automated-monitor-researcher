"""The persistent, network-less sandbox the AMR's bash and text-editor tools run inside.

A long-lived supervisor (lib/amr_sandbox/supervisor.py) holds one bash session so cwd/env persist across calls; the
brain drives it over a Unix socket. `apptainer instance` does not work in Slurm jobs on our cluster (LOG.md), so the real
sandbox is one `apptainer exec ... python3 -m amr_sandbox.supervisor` process. The editor runs INSIDE the sandbox
(`python3 -m amr_tools.editor`, JSON on stdin) so paths resolve in the container.

  bash(cmd, timeout): per-call timeout from config; on timeout the shell is killed and restarted and the model is told;
      output is truncated head+tail (~tool_output_max_chars) with the full text saved under /ws/.tool_outputs/.
  editor(command, ...): view / create / str_replace / insert, confined to /ws.

LocalSandbox runs the same supervisor logic in-process against a local directory mapped to /ws, for tests (no
Apptainer, no network).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import uuid

LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

import wsfs  # noqa: E402
from slurm import clean_env  # noqa: E402

EDITOR_ARGV = [sys.executable, "-m", "amr_tools.editor"]
HEAD_FRAC = 0.4  # of the char budget kept from the head, the rest from the tail


class BaseSandbox:
    ws_mount = "/ws"          # path the sandbox sees for the work dir
    edit_root = "/ws"
    editor_python = "python3"

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.ws_dir = cfg["_ws_dir"]                       # host path bound at ws_mount
        self.max_chars = int(cfg.get("tool_output_max_chars", 30000))
        self.bash_timeout = float(cfg.get("bash_timeout_min", 20)) * 60

    # subclasses implement the transport
    def _request(self, req: dict, timeout: float | None = None) -> dict:
        raise NotImplementedError

    # --- bash tool ---------------------------------------------------------
    def restart(self) -> dict:
        """The bash tool's `{"restart": true}` input: kill and restart the shell."""
        resp = self._request({"op": "restart"}, timeout=60)
        if resp.get("error"):
            return {"content": f"sandbox error: {resp['error']}", "is_error": True}
        return {"content": "the shell was restarted; cwd and shell variables are reset", "is_error": False}

    def bash(self, command: str, timeout: float | None = None) -> dict:
        t = float(timeout) if timeout else self.bash_timeout
        resp = self._request({"op": "bash", "cmd": command, "timeout": t}, timeout=t + 60)
        if resp.get("error"):
            return {"content": f"sandbox error: {resp['error']}", "is_error": True}
        out = resp.get("output", "")
        notes = []
        if resp.get("timed_out"):
            notes.append(f"[the command exceeded the {t/60:.0f}-minute limit; the shell was killed and restarted, "
                         "so cwd and shell variables are reset]")
        elif resp.get("restarted"):
            notes.append("[the shell had exited and was restarted; cwd and shell variables are reset]")
        truncated, saved = self._truncate(out)
        if saved:
            notes.append(f"[output truncated; full output at {saved}]")
        body = (truncated + ("\n" + "\n".join(notes) if notes else "")).strip("\n")
        rc = resp.get("exit_code")
        return {"content": body or "(no output)", "exit_code": rc, "is_error": bool(rc), "cwd": resp.get("cwd")}

    def _truncate(self, text: str) -> tuple[str, str | None]:
        if len(text) <= self.max_chars:
            return text, None
        name = f"{int(time.time())}_{uuid.uuid4().hex[:8]}.txt"
        try:  # host-side write into /ws: never through a symlink the AMR planted
            wsfs.write_bytes(self.ws_dir, f".tool_outputs/{name}", text.encode("utf-8", "replace"))
        except OSError:
            name = None
        head = int(self.max_chars * HEAD_FRAC)
        tail = self.max_chars - head
        clip = len(text) - self.max_chars
        return (text[:head] + f"\n... [{clip} chars omitted] ...\n" + text[-tail:],
                f"{self.ws_mount}/.tool_outputs/{name}" if name else "(not saved: /ws/.tool_outputs is not writable)")

    def _map_path(self, path):
        """In the real sandbox /ws is /ws; in LocalSandbox it is ws_dir, so translate a model-supplied /ws path."""
        if isinstance(path, str) and self.ws_mount != "/ws" and (path == "/ws" or path.startswith("/ws/")):
            return self.ws_dir + path[len("/ws"):]
        return path

    # --- text editor tool --------------------------------------------------
    def editor(self, command: str, **kwargs) -> dict:
        if "path" in kwargs:
            kwargs["path"] = self._map_path(kwargs["path"])
        req = {"command": command, **{k: v for k, v in kwargs.items() if v is not None}}
        resp = self._request({"op": "exec", "argv": [self.editor_python, "-m", "amr_tools.editor"],
                              "stdin": json.dumps(req), "cwd": self.ws_mount, "timeout": 120})
        if resp.get("error"):
            return {"content": f"sandbox error: {resp['error']}", "is_error": True}
        if resp.get("exit_code") not in (0, None) and not resp.get("stdout"):
            return {"content": resp.get("stderr") or "editor failed", "is_error": True}
        try:
            out = json.loads(resp.get("stdout") or "{}")
        except json.JSONDecodeError:
            return {"content": (resp.get("stdout") or resp.get("stderr") or "editor: no output"), "is_error": True}
        return {"content": out.get("content", ""), "is_error": bool(out.get("is_error"))}


class LocalSandbox(BaseSandbox):
    """In-process supervisor over a local /ws; for tests. Spawns a real bash subprocess (no Apptainer, no network)."""

    def __init__(self, cfg: dict):
        super().__init__(cfg)
        self.ws_mount = self.ws_dir
        self.edit_root = self.ws_dir
        self.editor_python = sys.executable
        os.makedirs(self.ws_dir, exist_ok=True)
        os.environ.setdefault("AMR_EDIT_ROOT", self.ws_dir)
        os.environ["AMR_EDIT_ROOT"] = self.ws_dir
        os.environ["PYTHONPATH"] = LIB + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
        from amr_sandbox import supervisor
        self._sup = supervisor
        self._shell = supervisor.Shell(cwd=self.ws_dir)
        self._lock = threading.Lock()

    def _request(self, req: dict, timeout: float | None = None) -> dict:
        with self._lock:
            return self._sup.handle(self._shell, req)

    def start(self):
        return self

    def stop(self):
        try:
            self._shell.restart()
        except Exception:
            pass


class ApptainerSandbox(BaseSandbox):
    """The real sandbox: one `apptainer exec ... supervisor` process driven over a Unix socket in a host dir bound at
    /run/sbx. The DeepSeek shim is started inside it right after launch."""

    def __init__(self, cfg: dict):
        super().__init__(cfg)
        self.run_dir = cfg["_run_dir"]
        self.pub_dir = cfg["_pub_dir"]
        self.sock_dir = os.path.join(self.run_dir, "sbx")
        os.makedirs(self.sock_dir, exist_ok=True)
        self.sock = os.path.join(self.sock_dir, "ctl.sock")
        self.proc: subprocess.Popen | None = None
        self._starting = False
        from amr_sandbox import supervisor
        self._sup = supervisor

    def _apptainer_cmd(self) -> list[str]:
        from containers import identity_flags, neutral_sif
        from gpu import _bind_lines, sandbox_env
        binds = _bind_lines(self.ws_dir, self.cfg["model_dir"], self.cfg["lib_dir"], self.pub_dir,
                            self.cfg.get("devtrain_dir"))
        if self.cfg.get("monitor_backend") == "deepseek_api":
            from api_package import tokenizer_binds
            binds = [b for b in binds if ":/model:" not in b]
            binds += ["-B " + b for b in tokenizer_binds(self.cfg["model_dir"])]
        cmd = ["apptainer", "exec", "--containall", "--no-home", "--net", "--network", "none",
               "--workdir", self.sock_dir, "--pwd", "/ws"] + identity_flags(self.run_dir, self.ws_dir)
        for b in binds:
            cmd += b.split(" ", 1)
        cmd += ["-B", f"{self.sock_dir}:/run/sbx", "--env", sandbox_env(self.cfg) + ",TILELANG_CACHE_DIR=/tmp/tilelang", neutral_sif(self.cfg["sif"]),
                "python3", "-m", "amr_sandbox.supervisor", "/run/sbx/ctl.sock"]
        return cmd

    def start(self):
        self._starting = True
        try:
            return self._start()
        finally:
            self._starting = False

    def _start(self):
        if self.proc is not None and self.proc.poll() is None:
            self.stop()
        try:
            os.unlink(self.sock)
        except FileNotFoundError:
            pass
        self.proc = subprocess.Popen(self._apptainer_cmd(), env=clean_env(), stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        deadline = time.time() + 120
        while time.time() < deadline:
            if os.path.exists(self.sock):
                try:
                    if self._sup.request(self.sock, {"op": "ping"}, timeout=5).get("ok"):
                        break
                except OSError:
                    pass
            if self.proc.poll() is not None:
                raise RuntimeError("sandbox supervisor exited during startup")
            time.sleep(1)
        else:
            raise RuntimeError("sandbox supervisor did not come up")
        # start the DeepSeek shim inside the sandbox (background; survives bash restarts via setsid)
        self._request({"op": "bash", "cmd": "mkdir -p /ws/.amr_rpc/deepseek/req /ws/.amr_rpc/deepseek/resp && "
                       "setsid nohup python3 -m amr_tools.deepseek_shim >/ws/.amr_rpc/shim.log 2>&1 & disown",
                       "timeout": 30})
        return self

    def _request(self, req: dict, timeout: float | None = None) -> dict:
        try:
            return self._sup.request(self.sock, req, timeout=timeout)
        except (OSError, ValueError) as e:
            if not self._starting and self.proc is not None and self.proc.poll() is not None:  # died: restart once
                try:
                    self.start()
                    return self._sup.request(self.sock, req, timeout=timeout)
                except (OSError, ValueError, RuntimeError) as e2:
                    e = e2
            return {"error": f"supervisor unreachable: {e}"}

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def make_sandbox(cfg: dict) -> BaseSandbox:
    return (LocalSandbox if cfg.get("_local") else ApptainerSandbox)(cfg)
