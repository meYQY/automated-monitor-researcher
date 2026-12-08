"""Background services for the brain, each a daemon thread with a stop Event.

  DeepSeekQueueWorker  — answers the file-queue RPC (amr_tools.deepseek_*): read a request on /ws, call the real
                         DeepSeek client (budget + logging), write the response atomically. A small thread pool so
                         deepseek_batch runs concurrently.
  GpuAccounting        — polls sacct and charges gpus x elapsed to the GPU-hour budget when a job ends.
  EvalTracking         — advances pending submissions; publishes score + gates to the leaderboard and findings.
  LogSync              — rsyncs runs/<run>/logs off-node every interval.
  ClockFlush           — folds the run clock into state.json so a crash loses at most one tick.
Report reminders and the iteration/time notices are injected into the live conversation by the controller (brain.py),
not here, because they must land as messages in the running turn.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

import wsfs


class _Loop(threading.Thread):
    def __init__(self, fn, interval: float, name: str, logger=None):
        super().__init__(daemon=True, name=name)
        self.fn = fn
        self.interval = interval
        self.stop_event = threading.Event()
        self.logger = logger

    def run(self):
        while not self.stop_event.is_set():
            try:
                self.fn()
            except Exception as e:  # a service never kills the run
                if self.logger:
                    self.logger.event(kind="service_error", service=self.name, error=repr(e))
            self.stop_event.wait(self.interval)

    def stop(self):
        self.stop_event.set()


class DeepSeekQueueWorker(threading.Thread):
    """Answers /ws/.amr_rpc/deepseek/req/<uid>.json into resp/<uid>.json. The queue lives in AMR-writable /ws, so
    every host-side open / write / unlink goes through wsfs (no symlinks, regular files only), and every request gets
    an answer (an {"error": ...} on any failure) so no client waits out its timeout."""

    REQ = ".amr_rpc/deepseek/req"
    RESP = ".amr_rpc/deepseek/resp"

    def __init__(self, ws_dir: str, deepseek_client, logger=None, max_workers: int = 32, poll: float = 0.25):
        super().__init__(daemon=True, name="deepseek-rpc")
        self.ws = ws_dir
        for d in (self.REQ, self.RESP):
            try:
                os.close(wsfs.open_dir(ws_dir, d, create=True))
            except OSError:
                pass
        self.client = deepseek_client
        self.logger = logger
        self.poll = poll
        self.stop_event = threading.Event()
        self.pool = ThreadPoolExecutor(max_workers=max_workers)
        self._seen: set[str] = set()
        self._seen_lock = threading.Lock()

    def _answer(self, name: str):
        uid = name[:-5]
        retired = False  # request answered and removed; until then this process never re-answers it (no re-billing)
        try:
            try:
                raw = wsfs.read_bytes(self.ws, f"{self.REQ}/{name}", limit=64 * 1024 * 1024)
                body = json.loads(raw)
            except FileNotFoundError:
                retired = True
                return
            except (OSError, ValueError) as e:
                resp = {"error": f"bad request file: {e}"}
            else:
                resp = (self.client.chat(body, tag="rpc") if isinstance(body, dict)
                        else {"error": "request must be a JSON object (an OpenAI chat-completions body)"})
            self._write(uid, resp)
            self._unlink_req(name)
            retired = True
        except Exception as e:  # never leave a client waiting
            if self.logger:
                self.logger.event(kind="service_error", service="deepseek-rpc", error=repr(e))
            try:
                self._write(uid, {"error": f"internal error: {e}"})
                self._unlink_req(name)
                retired = True
            except Exception:
                pass
        finally:
            if retired:
                with self._seen_lock:
                    self._seen.discard(name)

    def _unlink_req(self, name: str):
        try:
            wsfs.unlink(self.ws, f"{self.REQ}/{name}")
        except FileNotFoundError:
            pass

    def _write(self, uid: str, obj: dict):
        wsfs.write_bytes(self.ws, f"{self.RESP}/{uid}.json", json.dumps(obj).encode())

    def run(self):
        while not self.stop_event.is_set():
            try:
                names = wsfs.listdir(self.ws, self.REQ, create=True)
            except OSError:  # e.g. the AMR replaced the queue dir with a symlink: serve nothing until it is fixed
                names = []
            for name in names:
                if not name.endswith(".json") or "/" in name:
                    continue
                with self._seen_lock:
                    if name in self._seen:
                        continue
                    self._seen.add(name)
                self.pool.submit(self._answer, name)
            self.stop_event.wait(self.poll)

    def stop(self):
        self.stop_event.set()
        self.pool.shutdown(wait=False, cancel_futures=True)


class Services:
    def __init__(self, cfg, state, logger, gpu=None, submissions=None, deepseek_client=None, pool=None):
        self.cfg = cfg
        self.state = state
        self.logger = logger
        self.threads: list = []
        ws = cfg["_ws_dir"]
        if deepseek_client is not None:
            self.threads.append(DeepSeekQueueWorker(ws, deepseek_client, logger))
        if gpu is not None:
            self.threads.append(_Loop(gpu.poll_and_account, 30, "gpu-accounting", logger))
        if submissions is not None:
            self.threads.append(_Loop(submissions.poll_pending, 60, "eval-tracking", logger))
        if pool is not None:
            self.threads.append(_Loop(pool.tick, 20, "pool-manager", logger))
        self.threads.append(_Loop(self.state.flush_clock, 30, "clock-flush", logger))
        dest = cfg.get("log_sync_dest")
        if dest:
            self.threads.append(_Loop(lambda: self._rsync(dest), 900, "log-sync", logger))

    def _rsync(self, dest: str):
        src = os.path.join(self.cfg["_run_dir"], "logs") + "/"
        subprocess.run(["rsync", "-a", src, dest], capture_output=True, text=True, timeout=600)

    def start(self):
        for t in self.threads:
            t.start()
        return self

    def stop(self):
        for t in self.threads:
            try:
                t.stop()
            except Exception:
                pass

    def stop_only(self, *names: str, timeout: float = 60.0) -> None:
        """Stop (and wait for) the named services only, e.g. the DeepSeek RPC at run end."""
        for t in self.threads:
            if t.name in names:
                try:
                    t.stop()
                    if t.is_alive():
                        t.join(timeout)
                except Exception:
                    pass
