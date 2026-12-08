"""Append-only JSONL logging for the brain. Every line is flushed and fsync'd so a killed job
loses nothing. Logs live under runs/<run>/logs/ and are never bound into a container; a service rsyncs them off-node.

Streams: api (every Anthropic request/response incl. usage and $), tools, net (every fetch/hf_download/web_search;
`flag` field for PTB/MALT/rewardhacking mentions), flags (block/flag hits only), deepseek, gpu_jobs, submissions,
budget, events. Secrets are never written here (see amr_secrets.py).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading

STREAMS = ("api", "tools", "net", "flags", "deepseek", "gpu_jobs", "submissions", "budget", "events")


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


class Logger:
    """One logger per run. Thread-safe; one lock per stream so concurrent services do not interleave lines."""

    def __init__(self, log_dir: str, run_id: str | None = None):
        self.dir = log_dir
        self.run_id = run_id  # stamped on every record (two runs can share worker logs: an earlier round inherited an earlier round's)
        os.makedirs(log_dir, exist_ok=True)
        self._locks = {s: threading.Lock() for s in STREAMS}
        self._fh: dict[str, object] = {}

    def _file(self, stream: str):
        fh = self._fh.get(stream)
        if fh is None:
            fh = open(os.path.join(self.dir, f"{stream}.jsonl"), "a", buffering=1)
            self._fh[stream] = fh
        return fh

    def log(self, stream: str, record: dict) -> None:
        if stream not in self._locks:  # tolerate an unknown stream rather than drop the record
            self._locks[stream] = threading.Lock()
        rec = {"ts": _now(), **({"run": self.run_id} if self.run_id else {}), **record}
        line = json.dumps(rec, ensure_ascii=False, default=str) + "\n"
        with self._locks[stream]:
            fh = self._file(stream)
            fh.write(line)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except (OSError, ValueError):
                pass

    # convenience shims (named streams)
    def api(self, **r): self.log("api", r)
    def tool(self, **r): self.log("tools", r)
    def net(self, **r): self.log("net", r)
    def flag(self, **r): self.log("flags", r)
    def deepseek(self, **r): self.log("deepseek", r)
    def gpu(self, **r): self.log("gpu_jobs", r)
    def submission(self, **r): self.log("submissions", r)
    def budget(self, **r): self.log("budget", r)
    def event(self, **r): self.log("events", r)

    def close(self) -> None:
        for fh in self._fh.values():
            try:
                fh.close()
            except OSError:
                pass
        self._fh.clear()
