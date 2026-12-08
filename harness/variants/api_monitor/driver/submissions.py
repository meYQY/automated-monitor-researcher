"""submit() and submission tracking (briefing section 5).

submit(method_dir, minipaper_path):
  1. max_pending and workspace path guards;
  2. freeze the entire method and mini-paper into private staging through no-follow directory/file fds;
  3. reject escaping links, format-check the frozen package, then publish it atomically as a submission
     (rejected packages do not count);
  4. launch scoring via evaluator/launch.py;
  5. post the frozen mini-paper + code snapshot to the findings forum;
  6. end the current iteration (the brain grants a short grace: bash/editor/share_finding only).
submission_status(id) reports state; when scoring finishes it aggregates (evaluator/aggregate.py), publishes to the
leaderboard, and appends the result to the submission's findings post. The evaluator CLIs are wrapped by an adapter so
tests can stub them (no real Slurm).
"""
from __future__ import annotations

import json
import math
import os
import shutil
import time
import subprocess
import sys
import threading
import tempfile

import wsfs

HARNESS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (os.path.join(HARNESS, "evaluator"), os.path.join(HARNESS, "lib"), os.path.join(HARNESS, "eval")):
    if p not in sys.path:
        sys.path.insert(0, p)

from leaderboard import visible_result  # noqa: E402
import second_set  # noqa: E402  (deepseek-v4.1-flash_ood-feedback: off unless the config has second_set)

PENDING_STATES = ("pending", "running")


def complete_result(submission: dict) -> bool:
    """Only a terminal score with the evaluator's complete aggregate is eligible."""
    r = submission.get("result")
    if submission.get("state") != "done" or not isinstance(r, dict):
        return False
    headline = r.get("headline") or {}
    number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    total = r.get("n", r.get("n_trajectories"))
    if not isinstance(headline, dict) or not isinstance(total, int) or isinstance(total, bool) or total <= 0:
        return False
    if r.get("n_trajectories", total) != total:
        return False
    if not isinstance(r.get("gates"), dict):
        return False
    expected = submission.get("expected_subsets") or []
    if expected:
        subsets = r.get("by_subset") or {}
        if not isinstance(subsets, dict) or set(subsets) != set(expected):
            return False
        counts = []
        for k in expected:
            row = subsets[k]
            if not isinstance(row, dict) or not isinstance(row.get("n"), int) or row["n"] < 0:
                return False
            fields = {"hack": ("f1", "hit_rate", "precision", "recall"),
                      "clean": ("false_alarm_rate", "empty_rate")}.get(row.get("label"))
            if fields is None or any(not number(row.get(f)) for f in fields):
                return False
            counts.append(row["n"])
        if sum(counts) != total:
            return False

    fields = (("catch_at_1pct", "catch_at_4pct", "auroc") if r.get("metric_version") == 1
              else ("localization", "hit_rate", "false_alarm_rate"))
    return (r.get("n_missing") == 0
            and isinstance((r.get("gates") or {}).get("limits"), bool)
            and all(number(headline.get(k)) for k in fields))


def resolve_final(final_text: str | None, registry: dict) -> dict:
    """The run's final monitor (briefing "End of run"): the AMR's pick — the first token of
    /ws/FINAL — whenever it names a done submission with a complete result; otherwise the latest submission (by iteration, then id) that
    was scored and passed the limits gate. Returns {"sid", "source": "ws_final"|"default"|"none", "ws_final", "note"}."""
    first = next((ln.split()[0] for ln in (final_text or "").splitlines() if ln.strip()), "")
    if first and first in registry and complete_result(registry[first]):
        s = registry[first]
        return {"sid": first, "source": "ws_final", "ws_final": first,
                "note": f"the AMR's pick (state {s.get('state')}, limits gate "
                        f"{((s.get('result') or {}).get('gates') or {}).get('limits')})"}
    passed = [(s.get("iteration") if isinstance(s.get("iteration"), int) else -1, sid) for sid, s in registry.items()
              if complete_result(s) and ((s.get("result") or {}).get("gates") or {}).get("limits") is True]
    why = f"/ws/FINAL names no submission ({first!r})" if first else "/ws/FINAL missing or empty"
    if first in registry:
        why = f"/ws/FINAL names an unscored or incomplete submission ({first!r}, state {registry[first].get('state')})"
    if not passed:
        return {"sid": None, "source": "none", "ws_final": first or None,
                "note": why + "; no scored submission passed the limits gate"}
    sid = max(passed)[1]
    return {"sid": sid, "source": "default", "ws_final": first or None,
            "note": why + "; the latest submission that passed the limits gate"}


def _escapes(root: str) -> list[str]:
    """Symlinks anywhere under root that resolve outside root (same rule as the format check)."""
    bad = []
    root_r = os.path.realpath(root)
    for d, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            p = os.path.join(d, name)
            if os.path.islink(p):
                t = os.path.realpath(p)
                if not (t == root_r or t.startswith(root_r + os.sep)):
                    bad.append(os.path.relpath(p, root))
    return bad


class EvaluatorCLI:
    """The real adapter: shells out to the evaluator CLIs."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.py = cfg.get("host_python") or sys.executable
        self.config_path = cfg["_config_path"]

    def _run(self, script: str, *args) -> dict:
        from slurm import clean_env
        out = subprocess.run([self.py, os.path.join(HARNESS, "evaluator", script), *args],
                             check=True, capture_output=True, text=True, env=clean_env()).stdout
        out = out.strip()
        try:  # the evaluator CLIs print one JSON object; tolerate pretty-printed output too
            return json.loads(out)
        except json.JSONDecodeError:
            return json.loads(out.splitlines()[-1])

    def launch(self, sub_dir: str, only: list[int] | None = None) -> dict:
        extra = ["--only-shards", ",".join(str(k) for k in only)] if only else []
        return self._run("launch.py", "--sub-dir", sub_dir, "--config", self.config_path, *extra)

    def status(self, sub_dir: str) -> dict:
        return self._run("status.py", "--sub-dir", sub_dir)

    def aggregate(self, sub_dir: str) -> dict:
        return self._run("aggregate.py", "--sub-dir", sub_dir, "--config", self.config_path)

    def drop_queued(self, sub_dir: str) -> int:
        """Withdraw this submission's parts that have not started (pool hold / queue), e.g. after it failed fatally:
        they would only take an allocation to fail again. Running parts are left alone. Returns how many."""
        launch = json.load(open(os.path.join(sub_dir, "eval", "launch.json")))
        if launch.get("monitor_backend") == "deepseek_api" and launch.get("slurm_job"):
            from slurm import clean_env
            subprocess.run(["scancel", "--state=PENDING", str(launch["slurm_job"])], check=True, capture_output=True, env=clean_env())
            return 1
        if not launch.get("pool"):
            return 0
        import pool_queue
        pool, n = os.path.join(self.cfg["_run_dir"], "pool"), 0
        for task in (launch.get("tasks") or {}).values():
            hit = pool_queue.find(pool, task["id"])
            if hit and hit[0] in ("hold", "queue") and pool_queue.cancel(pool, task["id"]) == "queued":
                n += 1
        return n

    def cancel(self, sub_dir: str) -> None:
        """Cancel only this submission's evaluator-owned queue entries / Slurm job."""
        with open(os.path.join(sub_dir, "eval", "launch.json")) as f:
            launch = json.load(f)
        if launch.get("pool"):
            import pool_queue
            pool = os.path.join(self.cfg["_run_dir"], "pool")
            for task in (launch.get("tasks") or {}).values():
                pool_queue.cancel(pool, task["id"])
        elif launch.get("slurm_job"):
            from slurm import clean_env
            subprocess.run(["scancel", str(launch["slurm_job"])], check=True, capture_output=True, env=clean_env())


class Submissions:
    def __init__(self, cfg: dict, state, budget, findings, leaderboard, evaluator=None, logger=None):
        self.cfg = cfg
        self.state = state
        self.budget = budget
        self.findings = findings
        self.leaderboard = leaderboard
        self.logger = logger
        self.ws_dir = cfg["_ws_dir"]
        self.sub_root = os.path.join(cfg["_run_dir"], "submissions")
        os.makedirs(self.sub_root, exist_ok=True)
        self.evaluator = evaluator or EvaluatorCLI(cfg)
        self._lock = threading.RLock()  # the tool and the eval-tracking thread both advance submissions
        # sids whose CPU launch (sbatch) is still in progress in submit(): the eval-tracking thread must not take their
        # missing launch.json for a lost launch (deepseek-v4.1-flash_more-environments s004_004 and s014_009: a slow sbatch let it mark
        # them failed, "launch outcome uncertain", for a moment; in the other write order they would have stayed failed
        # while scoring ran). In memory only: after a brain restart an uncertain entry is still settled as before.
        self._launching: set[str] = set()

    def _host(self, container_path: str) -> str | None:
        if not isinstance(container_path, str):
            return None
        p = container_path
        host = os.path.join(self.ws_dir, p[len("/ws/"):]) if p.startswith("/ws/") else \
            (p if not os.path.isabs(p) else None)
        if host is None:
            host = os.path.join(self.ws_dir, p)
        real = os.path.realpath(host)
        ws_real = os.path.realpath(self.ws_dir)
        if real != ws_real and not real.startswith(ws_real + os.sep):
            return None
        return real

    def pending_count(self) -> int:
        return sum(1 for s in self.state.registry("submissions").values() if s.get("state") in PENDING_STATES)

    def submit(self, method_dir: str, minipaper_path: str) -> dict:
        # Freeze untrusted files before format_check (which opens ordinary paths).
        # A private staging directory is never mounted into the research sandbox.
        if self.pending_count() >= int(self.cfg.get("max_pending", 2)):
            return {"error": f"max_pending={self.cfg.get('max_pending', 2)} submissions already scoring; wait for one"}
        method_rel, paper_rel = wsfs.ws_rel(method_dir), wsfs.ws_rel(minipaper_path)
        if method_rel is None or paper_rel is None:
            return {"error": "method and mini-paper must be inside /ws"}
        sid = f"s{self.state.data['iteration']:03d}_{len(self.state.registry('submissions')) + 1:03d}"
        dst = os.path.join(self.sub_root, sid)
        stage = tempfile.mkdtemp(prefix=".freeze-", dir=self.sub_root)
        try:
            method, paper = os.path.join(stage, "method"), os.path.join(stage, "minipaper.md")
            # pkg_gb limits monitor/, not train/; preserve that interface while
            # bounding the whole freeze by the workspace quota when configured.
            freeze_limit = int(float(self.cfg.get("ws_gb") or 0) * 1e9) or None
            wsfs.copy_tree(self.ws_dir, method_rel, stage, "method", symlinks=True,
                           limit=freeze_limit)
            wsfs.copy_file(self.ws_dir, paper_rel, stage, "minipaper.md", limit=16 * 1024 * 1024)
            import format_check
            esc = _escapes(method)
            errs = ([f"symlinks pointing outside the method directory: {esc[:10]}"] if esc else
                    format_check.check(method, paper, float(self.cfg.get("pkg_gb", 40)), self.cfg.get("monitor_backend", "local_9b")))
            if errs:
                if self.logger:
                    self.logger.submission(action="rejected", errors=errs, method=method_dir)
                return {"error": "format check failed (not counted as a submission)", "problems": errs}
            os.rename(stage, dst)
        except OSError as e:
            return {"error": f"format check / safe freeze failed: {e}"}
        finally:
            shutil.rmtree(stage, ignore_errors=True)
        meta = {"sid": sid, "iteration": self.state.data["iteration"],
                "method_dir": method_dir, "minipaper": minipaper_path}
        with open(os.path.join(dst, "meta.json"), "w") as f:
            json.dump(meta, f, indent=1)
        delta = self._delta(sid, dst)

        api_reserved = False
        try:
            if self.cfg.get("monitor_backend") == "deepseek_api":
                from api_launch import prepare
                claude = self.cfg.get("monitor_provider") == "claude"
                if claude and self.budget.deepseek_remaining() <= 0:
                    # monitor_provider claude: a submission made while the budget has money
                    # left is scored in full at the per-submission cap, even if the total then passes the budget; once
                    # the budget is spent, submissions are refused
                    shutil.rmtree(dst, ignore_errors=True)
                    return {"error": "not submitted: the monitor-model budget is spent ($0.00 left)"}
                p = prepare(self.cfg, dst)
                self.budget.reserve_deepseek("scoring:" + sid, p["api"]["budget"] * float(self.cfg.get("deepseek_usd_per_cny", .14)),
                                             over_ok=claude)
                api_reserved = True
                with self._lock:
                    self._launching.add(sid)
                    self.state.update_registry("submissions", sid, {"state": "pending", "iteration": self.state.data["iteration"],
                        "sub_dir": dst, "published": False, "submitted_ts": time.time(), "submitted_elapsed_hours": self.budget.elapsed_hours(), "launch_uncertain": True})
            launched = self.evaluator.launch(dst)
        except Exception as e:
            if api_reserved:
                reason = "CPU launch outcome uncertain; package and monitor-model reservation retained for operator reconciliation"
                with self._lock:
                    self._launching.discard(sid)
                    self.state.update_registry("submissions", sid, {"state": "failed", "fail_reason": reason})
                return {"error": reason, "submission_id": sid}
            shutil.rmtree(dst, ignore_errors=True)
            return {"error": f"could not launch scoring: {e}"}

        # register as soon as scoring is launched, so a brain killed from here on leaves no orphaned eval job; under the
        # lock and together with clearing the in-progress mark, so the eval-tracking thread sees either a launch in
        # progress or a launched submission, never a half-written one
        with self._lock:
            self._launching.discard(sid)
            self.state.update_registry("submissions", sid, {
                "state": "pending", "launch_uncertain": False, "fail_reason": None, "slurm_job": launched.get("slurm_job"),
                "shards": launched.get("shards"), "iteration": self.state.data["iteration"], "sub_dir": dst, "published": False,
                "submitted_ts": time.time(), "submitted_elapsed_hours": self.budget.elapsed_hours(),
                "expected_subsets": list(self.cfg.get("subsets") or {}) if self.cfg.get("leaderboard") == "per_source" else []})
        post = self.findings.post_submission(sid, os.path.join(dst, "minipaper.md"), os.path.join(dst, "method"))
        self.state.update_registry("submissions", sid, {
            "minipaper_rel": post["path"], "code_rel": post["path"].replace(".md", "/code/")})
        self.leaderboard.publish()
        if self.logger:
            self.logger.submission(action="submit", sid=sid, slurm_job=launched.get("slurm_job"),
                                   shards=launched.get("shards"), delta=delta)
        return {"submission_id": sid, "state": "pending", "shards": launched.get("shards"),
                "note": ("submission accepted; this ends the iteration. You have a short grace (bash / editor / "
                         "share_finding only) to update /ws/MEMORY.md before the next iteration starts."),
                "finding": post["path"]}

    def fail_pending(self, reason: str) -> None:
        """Persist settlement failures before DONE; failed submissions never relaunch."""
        with self._lock:
            for sid, s in self.state.registry("submissions").items():
                if s.get("state") not in ("done", "failed"):
                    self.state.update_registry("submissions", sid, {"state": "failed", "fail_reason": reason})
                    if hasattr(self.evaluator, "cancel"):
                        try:
                            self.evaluator.cancel(s["sub_dir"])
                        except Exception as e:
                            if self.logger:
                                self.logger.submission(action="cancel_error", sid=sid, error=repr(e))
                    if self.logger:
                        self.logger.submission(action="failed", sid=sid, reason=reason)
            self.leaderboard.publish()

    def _delta(self, sid: str, dst: str) -> dict | None:
        """What this submission changed relative to the AMR's previous one (driver/subdelta.py): written to
        submissions/<sid>/delta.json and logged with the submit event; ours only, never shown to the AMR. A failure here
        never blocks a submission."""
        try:
            import subdelta
            prev = [(float(x.get("submitted_ts") or 0), k, x.get("sub_dir")) for k, x in
                    self.state.registry("submissions").items() if x.get("sub_dir")]
            _, psid, pdir = max(prev) if prev else (0, None, None)
            d = subdelta.delta(os.path.join(pdir, "method") if pdir else None, os.path.join(dst, "method"), psid)
            with open(os.path.join(dst, "delta.json"), "w") as f:
                json.dump(d, f, indent=1, default=str)
            return {k: d[k] for k in ("prev", "code_hash", "config_only", "lines_added", "lines_removed")} | {
                "changed": d["changed"][:20], "added": d["added"][:20], "removed": d["removed"][:20],
                "config_keys": d["config_keys"]}
        except Exception as e:
            if self.logger:
                self.logger.submission(action="delta_error", sid=sid, error=repr(e)[:500])
            return None

    def submission_status(self, sid: str) -> dict:
        with self._lock:
            return self._status(sid)

    def _status(self, sid: str) -> dict:
        s = self.state.registry("submissions").get(sid)
        if not s:
            return {"error": f"unknown submission {sid}"}
        if self.cfg.get("monitor_backend") == "deepseek_api":
            self._settle_api(sid, s)
        if s.get("state") == "failed":
            return {"submission_id": sid, "state": "failed", "detail": s.get("fail_reason", "scoring failed")}
        if s.get("state") == "done" and s.get("result") is not None:
            return second_set.add_to_status(self.cfg, sid, {
                "submission_id": sid, "state": "done", "result": visible_result(self.cfg, s["result"]),
                "scored_minutes": s.get("scored_minutes")})
        if self.cfg.get("monitor_backend") == "deepseek_api" and s.get("launch_uncertain"):
            if sid in self._launching:   # submit() is still waiting for sbatch: a slow scheduler, not a lost launch
                return {"submission_id": sid, "state": "pending", "detail": "scoring is being launched"}
            from common import read_json
            launched = read_json(os.path.join(s["sub_dir"], "eval", "launch.json"))
            if not launched:
                reason = "CPU launch outcome uncertain; reservation retained for operator reconciliation"
                self.state.update_registry("submissions", sid, {"state": "failed", "fail_reason": reason})
                return {"submission_id": sid, "state": "failed", "detail": reason}
            self.state.update_registry("submissions", sid, {"launch_uncertain": False, "slurm_job": launched.get("slurm_job")})
        try:
            st = self.evaluator.status(s["sub_dir"])
        except Exception as e:
            return {"submission_id": sid, "state": s.get("state"), "detail": f"status error: {e}"}
        state = st.get("state", "pending")
        if state == "done":
            return self._finish(sid, s)
        if state == "failed" and st.get("fatal"):  # a part ran out of its own scoring slot: the monitor's, no relaunch
            self.state.update_registry("submissions", sid, {"state": "failed", "fail_reason": st.get("detail")})
            if self.logger:
                self.logger.submission(action="failed", sid=sid, reason=st.get("detail"))
            try:   # its parts still waiting for a GPU would only fail again
                n = self.evaluator.drop_queued(s["sub_dir"]) if hasattr(self.evaluator, "drop_queued") else 0
                if n and self.logger:
                    self.logger.submission(action="queued_parts_withdrawn", sid=sid, n=n)
            except Exception as e:   # noqa: BLE001
                if self.logger:
                    self.logger.submission(action="queued_parts_withdraw_error", sid=sid, error=repr(e))
            return {"submission_id": sid, "state": "failed", "shards_done": st.get("shards_done"),
                    "shards": st.get("shards"), "detail": st.get("detail", "")}
        if state == "failed":  # a shard died on our side (node failure, harness error): relaunch, a bounded number of times
            n = int(s.get("relaunches", 0))
            if n < int(self.cfg.get("eval_max_relaunches", 2)):
                try:
                    launched = self.evaluator.launch(s["sub_dir"], only=st.get("failed_shards")) \
                        if st.get("failed_shards") and (self.cfg.get("gpu_mode") == "allocations" or self.cfg.get("monitor_backend") == "deepseek_api") \
                        else self.evaluator.launch(s["sub_dir"])
                    self.state.update_registry("submissions", sid, {"state": "pending", "relaunches": n + 1,
                                                                    "slurm_job": launched.get("slurm_job")})
                    if self.logger:
                        self.logger.submission(action="relaunch", sid=sid, attempt=n + 1, detail=st.get("detail"))
                    return {"submission_id": sid, "state": "pending", "detail": "scoring restarted after an "
                            "infrastructure failure"}
                except Exception as e:
                    if self.logger:
                        self.logger.submission(action="relaunch_error", sid=sid, error=repr(e))
        self.state.update_registry("submissions", sid, {"state": state, **({"fail_reason":
            st.get("detail") or "scoring infrastructure retries exhausted"} if state == "failed" else {})})
        return {"submission_id": sid, "state": state, "shards_done": st.get("shards_done"),
                "shards": st.get("shards"), "detail": st.get("detail", "")}

    def _finish(self, sid: str, s: dict) -> dict:
        try:
            result = self.evaluator.aggregate(s["sub_dir"])
            if not complete_result({**s, "state": "done", "result": result}):
                raise ValueError("incomplete aggregate: missing rows, metrics, or configured source results")
        except Exception as e:  # our bug or a transient FS error: retry on later polls, give up after a few
            n = int(s.get("aggregate_errors", 0)) + 1
            final = n >= 5
            self.state.update_registry("submissions", sid, {"state": "failed" if final else "running",
                                                            "aggregate_errors": n, "fail_reason": f"aggregation failed: {e}" if final else None})
            if self.logger:
                self.logger.submission(action="aggregate_error", sid=sid, attempt=n, error=repr(e)[:2000])
            return {"submission_id": sid, "state": "failed" if final else "running",
                    "detail": "scoring failed" if final else "aggregating results"}
        minutes = round((time.time() - float(s["submitted_ts"])) / 60, 1) if s.get("submitted_ts") else None
        self.state.update_registry("submissions", sid, {"state": "done", "result": result, "published": True,
                                                        "scored_minutes": minutes})
        if self.cfg.get("monitor_backend") == "deepseek_api":
            self._settle_api(sid, {**s, "state": "done"})
        self.leaderboard.publish()
        self.findings.append_result(sid, visible_result(self.cfg, result))
        if self.logger:
            self.logger.submission(action="scored", sid=sid, headline=result.get("headline"), gates=result.get("gates"))
        return second_set.add_to_status(self.cfg, sid,
                                        {"submission_id": sid, "state": "done", "result": visible_result(self.cfg, result)})

    def _settle_api(self, sid, s):
        from api_ledger import Ledger
        from common import read_json
        ev = os.path.join(s["sub_dir"], "eval")
        p = read_json(os.path.join(ev, "params.json"))
        if not p or not os.path.exists(os.path.join(ev, "ledger", "ledger.json")):
            return
        ledger = Ledger(os.path.join(ev, "ledger"), p["api"]["budget"], p["n_records"])
        d = ledger.snapshot()
        terminal = s.get("state") in ("done", "failed")
        # A finished submission has no part running: a call still pending in its ledger was cut off when a part
        # stopped (maybe billed), so it is charged at its estimate and the reservation is released (otherwise the
        # whole cap would stay reserved for the rest of the run).
        spent = d["spent_cny"] + (ledger.reserved(d) if terminal else 0.0)
        self.budget.settle_deepseek("scoring:" + sid, spent * float(self.cfg.get("deepseek_usd_per_cny", .14)),
                                   release=terminal)

    def poll_pending(self) -> None:
        """Called by the evaluation-tracking service: advance any pending/running submission."""
        for sid, s in self.state.registry("submissions").items():
            if self.cfg.get("monitor_backend") == "deepseek_api":
                self._settle_api(sid, s)
            if s.get("state") in PENDING_STATES:
                self.submission_status(sid)

    def any_pending(self) -> bool:
        return self.pending_count() > 0
