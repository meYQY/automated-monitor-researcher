"""Durable run state (runs/<run>/state.json), written atomically so a killed brain job resumes cleanly.

Holds: the run clock (active seconds across all brain jobs), the current iteration number, budgets, the GPU-job and
submission registries, pending count, finding counter, and the previous iteration's end note. A fresh brain job
(new Slurm job, afterany dependency) loads this and continues: the clock keeps counting, registries and budgets carry
over, and a new iteration starts. Thread-safe (one lock); every mutation persists.
"""
from __future__ import annotations

import json
import os
import threading
import time


def _default() -> dict:
    return {
        "run_clock": {"active_seconds": 0.0},
        "iteration": 0,
        "budgets": {"anthropic_usd": 0.0, "deepseek_usd": 0.0, "gpu_hours": 0.0, "brain_usd": 0.0},
        "gpu_jobs": {},        # id -> {gpus, hours, state, submit_ts, elapsed_h, charged, script}
        "allocations": {},     # a001 -> {gpus, hours, slurm_id, state queued|running|ended, started, charged_h, ...}
        "submissions": {},     # sid -> {method_dir, slurm_job, shards, state, result, published, iteration}
        "finding_counter": 0,
        "last_report_elapsed_h": 0.0,
        "prev_end_note": None,
        "final_report_written": False,
        "stopped": False,
    }


class State:
    def __init__(self, path: str, time_fn=time.time):
        self.path = path
        self.time_fn = time_fn
        self.lock = threading.RLock()
        self.data = _default()
        self._seg_start: float | None = None  # wall start of the current run-clock segment
        if os.path.exists(path):
            self.load()

    def load(self) -> None:
        with self.lock:
            with open(self.path) as f:
                loaded = json.load(f)
            d = _default()
            d.update(loaded)
            self.data = d

    def save(self) -> None:
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.data, f, indent=1, default=str)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)

    # --- run clock ---------------------------------------------------------
    def start_segment(self) -> None:
        """Open the clock segment once per brain process; an open one keeps running (flush_clock folds it), so time
        between iterations (idle wait, error back-off) is counted."""
        with self.lock:
            if self._seg_start is None:
                self._seg_start = self.time_fn()

    def elapsed_seconds(self) -> float:
        with self.lock:
            base = self.data["run_clock"]["active_seconds"]
            if self._seg_start is not None:
                base += max(0.0, self.time_fn() - self._seg_start)
            return base

    def flush_clock(self) -> None:
        """Fold the current segment into active_seconds and start a new one (so a crash loses only one tick)."""
        with self.lock:
            now = self.time_fn()
            if self._seg_start is not None:
                self.data["run_clock"]["active_seconds"] += max(0.0, now - self._seg_start)
                self._seg_start = now
            self.save()

    def pause_clock(self) -> None:
        """Fold the current segment into active_seconds and close it: nothing more is counted in this process (the
        clock-flush service only saves) until start_segment, i.e. a brain that resumes the run (brain.pause_on_budget)."""
        with self.lock:
            self.flush_clock()
            self._seg_start = None

    # --- generic accessors -------------------------------------------------
    def next_iteration(self) -> int:
        with self.lock:
            self.data["iteration"] += 1
            self.save()
            return self.data["iteration"]

    def set(self, key: str, value) -> None:
        with self.lock:
            self.data[key] = value
            self.save()

    def get(self, key: str, default=None):
        with self.lock:
            return self.data.get(key, default)

    def update_registry(self, kind: str, key: str, value: dict) -> None:
        with self.lock:
            self.data[kind][str(key)] = {**self.data[kind].get(str(key), {}), **value}
            self.save()

    def registry(self, kind: str) -> dict:
        with self.lock:
            return dict(self.data[kind])
