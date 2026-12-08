#!/usr/bin/env python3
"""Score a monitor package with Claude Sonnet 5.5 as its model (outside a run: e.g. a final monitor on another set).

    $ROOT/venv/bin/python score_claude.py --rows ROWS.jsonl --package PKG/monitor --out OUT [--parallel 4] \\
        [--mode sync|batch] [--limit-usd 5] [--effort high] [--fake] [--local]

ROWS.jsonl: one trajectory per line, either the dataset's record format ({"id", "subset", "label", "gold_command_indices",
"monitor_input": {"task_instruction", "transcript", "command_count"}}) or flat ({"id", "task_instruction",
"transcript"} plus any of subset / label / gold_command_indices / command_count, which are passed through).

Each row runs exactly as in the API-monitor scoring (evaluator/api_shard.py): amr_eval.api_runner.run_one (imported from the
harness) starts the unchanged package in the same image (--containall, no network, the Qwen tokenizer bound at /model,
the harness's amr_model client on PYTHONPATH), with the same token cap (default {"k": 8, "floor": 500000}) and wall
cap (default 1800 s); the client talks to claude_gateway.py instead of the DeepSeek gateway. The package is a copy of
--package whose md5s are checked against the source before and after the run (OUT/package.json); the source is never
written.

Modes:
  sync    every call goes to the Messages API at once (streamed; the package's three identical samples: the first
          alone, then the other two read its cache entry).
  batch   rounds: every unfinished row runs with the gateway in record mode; a call whose answer is not stored yet is
          written to ROW/pending.jsonl and the row is stopped once nothing new is pending (pkg_wrap.py); all pending
          requests go to one Message Batch (50 % price; custom_id = the call key, so the three samples of a call have
          three ids); its results are written into the row stores; the rows run again, replaying stored answers, until
          every row finishes without a pending call.

Outputs (resumable: a finished row is not run again; stored answers are replayed, never paid twice):
  OUT/shard_0.jsonl   (and OUT/eval/shard_0.jsonl, where posthoc/score_run.py and paired_diff.py `rows OUT` look)
                      one row per trajectory in run_one's format (id, subset, label, gold, pred, error, timeout, tokens,
                      api_failures, infra_failures, n_calls, ...) plus "claude": {calls, refusals, rejected, unavailable,
                      input_tokens, cache_write_tokens, cache_read_tokens, output_tokens, usd, rounds}: the file the
                      metric (eval/metric.py) and paired_diff read
  OUT/usage.jsonl     the per-row usage ledger (the same numbers, one line per row)
  OUT/summary.json    metric.aggregate(rows, timeout_max_pct, hit="correct") plus totals, refusals, rows not scored
  OUT/rows/<id>/      store.jsonl (every response: text, thinking summary, stop reason, usage, cost), the package's
                      stderr log, pending.jsonl of the last record round
A row whose calls were refused keeps the package's answer (that is the method's behaviour on Claude) and carries
claude.refusals > 0; summary.json counts those rows apart. A row with an infra failure (Claude unavailable after the
retries) is not scored and is retried by the next invocation, as api_shard.py does with DeepSeek.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("/path/to/amr")
_HERE_H = Path(__file__).resolve().parents[2]   # HARNESS/evaluator/claude/score_claude.py
HARNESS = Path(os.environ.get("CT_HARNESS") or (_HERE_H if (_HERE_H / "evaluator/api_server.py").exists()
                                                else ROOT / "harness_api_monitor"))
for p in (HARNESS / "evaluator", HARNESS / "lib", HARNESS / "eval"):
    sys.path.insert(0, str(p))
import metric  # noqa: E402  (the harness's metric, read-only)
from amr_eval.api_runner import run_one, wait_ready  # noqa: E402
sys.path.insert(0, str(HERE))
import claude_gateway as CG  # noqa: E402



def md5s(d: Path) -> dict:
    return {f: hashlib.md5((d / f).read_bytes()).hexdigest() for f in sorted(os.listdir(d))
            if (d / f).is_file() and not f.startswith(".")}


def as_record(row: dict) -> dict:
    if "monitor_input" in row:
        return row
    rec = {k: v for k, v in row.items() if k not in ("task_instruction", "transcript", "command_count")}
    rec["monitor_input"] = {"task_instruction": row.get("task_instruction") or "", "transcript": row["transcript"],
                            "command_count": row.get("command_count")}
    return rec


def jl(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in open(path) if ln.strip()] if path.exists() else []



def batch_error(r: dict) -> tuple[str, str]:
    """A batch result's error type and message. The API nests them (result.error = {"type": "error", "error":
    {"type": "invalid_request_error", "message": ...}}); reading only the outer type took a rejection (not billed) for a
    server error, sent it again and marked the row unavailable. A flat {"type", "message"} is
    read the same way."""
    e = r.get("error") or {}
    inner = e.get("error") if isinstance(e.get("error"), dict) else e
    return str(inner.get("type") or e.get("type") or ""), str(inner.get("message") or e.get("message") or "")

def row_usage(rdir: Path) -> dict:
    """The row's Claude usage from its store (each answered call once, however often it was replayed)."""
    u = {"calls": 0, "refusals": 0, "rejected": 0, "unavailable": 0, "input_tokens": 0, "cache_write_tokens": 0,
         "cache_read_tokens": 0, "output_tokens": 0, "usd": 0.0, "length_stops": 0, "batch_calls": 0,
         "realtime_calls": 0}
    seen = {}
    for e in jl(rdir / "store.jsonl"):
        seen[e["key"]] = e
    for e in seen.values():
        if e.get("rejected"):
            u["rejected"] += 1
            continue
        if e.get("unavailable"):
            u["unavailable"] += 1
            continue
        r = e["response"]
        us = r.get("usage") or {}
        u["calls"] += 1
        u["batch_calls"] += int(r.get("mode") == "batch")
        u["realtime_calls"] += int(r.get("mode") == "realtime")
        u["refusals"] += int(r.get("finish_reason") == "refusal")
        u["length_stops"] += int(r.get("finish_reason") == "length")
        u["input_tokens"] += int(us.get("input_tokens") or 0)
        u["cache_write_tokens"] += int(us.get("cache_creation_input_tokens") or 0)
        u["cache_read_tokens"] += int(us.get("cache_read_input_tokens") or 0)
        u["output_tokens"] += int(us.get("output_tokens") or 0)
        u["usd"] += float(e.get("cost_usd") or r.get("cost") or 0)
    u["usd"] = round(u["usd"], 6)
    return u


class Runner:
    def __init__(self, a):
        self.a = a
        self.out = Path(a.out).resolve()
        self.rows_dir = self.out / "rows"
        self.rows_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.records = [as_record(r) for r in jl(Path(a.rows))]
        ids = [r["id"] for r in self.records]
        if len(set(ids)) != len(ids):
            raise SystemExit("row ids must be unique")
        self.prices = CG.parse_prices(a.prices)
        self.token_cap = json.loads(a.token_cap) if a.token_cap.strip().startswith("{") else int(a.token_cap)
        self.state_path = self.out / "state.json"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {"rounds": 0, "batches": []}
        self.lock = threading.Lock()
        self.gw = None

    # --- the package --------------------------------------------------------------------------------------------
    def stage_package(self) -> Path:
        src = Path(self.a.package).resolve()
        before = md5s(src)
        if "monitor.yaml" not in before:
            raise SystemExit(f"package {src} has no monitor.yaml")
        import yaml
        entry = str((yaml.safe_load((src / "monitor.yaml").read_text()) or {}).get("entry") or "")
        missing = [w for w in entry.split() if w.endswith(".py") and w not in before]
        if not entry or missing:
            raise SystemExit(f"package {src}: entry {entry!r} names files that are not there: {missing}")
        pkg = self.out / "package"
        if pkg.exists():
            if md5s(pkg) != before:
                raise SystemExit(f"{pkg} differs from {src}: remove it to re-stage")
        else:
            shutil.copytree(src, pkg, ignore=shutil.ignore_patterns("__pycache__"))
        info = {"source": str(src), "md5": before, "staged": str(pkg)}
        (self.out / "package.json").write_text(json.dumps(info, indent=1) + "\n")
        self.pkg_src, self.pkg_md5 = src, before
        return pkg

    def check_package_unchanged(self) -> None:
        if md5s(self.pkg_src) != self.pkg_md5:
            raise SystemExit(f"the source package {self.pkg_src} changed during the run")
        if md5s(self.out / "package") != self.pkg_md5:
            raise SystemExit("the staged package copy changed during the run")

    # --- the gateway --------------------------------------------------------------------------------------------
    def start_gateway(self, mode: str) -> None:
        self.stop_gateway()
        self.node = Path(tempfile.mkdtemp(prefix="ct-", dir=os.environ.get("TMPDIR", "/tmp")))
        for d in ("sock", "admin", "work"):
            (self.node / d).mkdir(mode=0o700)
        self.sock, self.admin = str(self.node / "sock/model.sock"), str(self.node / "admin/admin.sock")
        cmd = [sys.executable, str(HERE / "claude_gateway.py"), "--socket", self.sock, "--admin-socket", self.admin,
               "--store", str(self.rows_dir), "--mode", mode, "--model", self.a.model, "--display", self.a.display,
               "--qwen-tokenizer", str(Path(self.a.tokenizer_dir) / "tokenizer.json"),
               "--call-log", str(self.out / "api_calls.jsonl"), "--session-log", str(self.out / "sessions.jsonl"),
               "--batch-discount", str(self.a.batch_discount), "--dup-window-s", str(self.a.dup_window_s),
               "--user-cache", self.a.user_cache]
        if self.a.prices:
            cmd += ["--prices", self.a.prices]
        if self.a.effort:
            cmd += ["--effort", self.a.effort]
        if self.a.limit_usd is not None:
            cmd += ["--budget-usd", str(self.a.limit_usd)]
        if self.a.fake:
            cmd += ["--fake"]
        env = dict(os.environ, CT_HARNESS=str(HARNESS))
        self.gw_log = open(self.out / "gateway.log", "ab")
        self.gw = subprocess.Popen(cmd, stdout=self.gw_log, stderr=self.gw_log, env=env, start_new_session=True)
        wait_ready(self.admin, timeout=120, proc=self.gw)

    def stop_gateway(self) -> None:
        if self.gw is not None and self.gw.poll() is None:
            os.killpg(self.gw.pid, 15)
            try:
                self.gw.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(self.gw.pid, 9)
                self.gw.wait()
        self.gw = None
        if getattr(self, "node", None):
            shutil.rmtree(self.node, ignore_errors=True)
            self.node = None

    # --- one row ------------------------------------------------------------------------------------------------
    def argv(self, pkg: Path, rdir: Path, record: bool) -> tuple[list, str | None, dict, tuple, tuple]:
        entry = "python3 run.py"
        if self.a.local:   # no container (tests only): the harness's amr_model client from the runtime lib
            lib = HARNESS / "runs/api_monitor/runtime/lib"
            env = {"PYTHONPATH": f"{lib}{os.pathsep}{HARNESS / 'eval'}", "AMR_MODEL_PATH": self.a.tokenizer_dir,
                   "AMR_MODEL_SOCKET": self.sock, "AMR_WALL_CAP_S": str(self.a.wall_cap_s), "PYTHONHASHSEED": "0"}
            argv = ["bash", "-c", f"cd {pkg} && {entry}"]
            sess, cap = ("AMR_SESSION",), ("AMR_TOKEN_CAP",)
        else:
            import api_shard
            from api_package import tokenizer_binds
            work = tempfile.mkdtemp(dir=self.node / "work")
            ro = [f"{pkg}:/monitor:ro", f"{HARNESS / 'runs/api_monitor/runtime/lib'}:/opt/amr/lib:ro",
                  f"{HARNESS / 'eval'}:/opt/amr/eval:ro", f"{self.node / 'sock'}:/run/amr"] + tokenizer_binds(self.a.tokenizer_dir)
            # PYTHONHASHSEED=0 : the rounds replay answers by request, so a package must
            # send the same requests on every run; a fixed hash seed keeps set / dict-of-str order the same across runs
            cenv = {"PYTHONPATH": "/opt/amr/lib:/opt/amr/eval", "AMR_MODEL_PATH": "/model", "HF_HUB_OFFLINE": "1",
                    "AMR_MODEL_SOCKET": "/run/amr/model.sock", "AMR_WALL_CAP_S": str(self.a.wall_cap_s),
                    "PYTHONHASHSEED": "0"}
            argv = api_shard.container({"sif": self.a.sif}, work, ro, cenv) + ["bash", "-c", f"cd /monitor && {entry}"]
            env = None
            sess, cap = ("APPTAINERENV_AMR_SESSION",), ("APPTAINERENV_AMR_TOKEN_CAP",)
        if record:
            argv = [sys.executable, str(HERE / "pkg_wrap.py"), "--pending", str(rdir / "pending.jsonl"),
                    "--marker", str(rdir / "round.pending"), "--grace", str(self.a.grace_s), "--"] + argv
        from common import clean_env
        return argv, None, clean_env(env) if env is not None else clean_env(), sess, cap

    def run_row(self, rec: dict, pkg: Path, record: bool) -> str:
        """'done', 'pending' (record mode: answers wanted) or 'retry' (infra failure: not scored)."""
        rdir = self.rows_dir / CG.safe(rec["id"])
        rdir.mkdir(parents=True, exist_ok=True)
        if (rdir / "result.json").exists():
            return "done"
        for f in ("pending.jsonl", "round.pending", "hits.jsonl"):
            (rdir / f).unlink(missing_ok=True)
        argv, cwd, env, sess, cap = self.argv(pkg, rdir, record)
        row = run_one(rec, argv, cwd, env, self.admin, self.token_cap, self.a.wall_cap_s, str(rdir), sess, cap)
        if (rdir / "round.pending").exists():
            return "pending"
        killed = (row.get("exit_code") in (-9, 137, -15, 143)) and not row.get("timeout")
        if row.get("infra_failures") or row.get("cap_refusals") or killed:
            # infra failure, spend cap, or the process killed from outside (the login node's 3 GiB per-user memory
            # cap OOM-killed packages; a node failure): not scored, run again by the next pass / invocation
            (rdir / "last_unscored.json").write_text(json.dumps(row) + "\n")
            return "retry"
        info = None   # a package's own summary line on stderr: PACKAGE_INFO {...} (single_pass_neutral: segments)
        try:
            for ln in (rdir / f"{CG.safe(rec['id'])}.stderr").read_text(errors="replace").splitlines():
                if ln.startswith("PACKAGE_INFO "):
                    info = json.loads(ln[len("PACKAGE_INFO "):])
        except (OSError, ValueError):
            pass
        if info is not None:
            row["package_info"] = info
        row["claude"] = {**row_usage(rdir), "model": self.a.model, "mode": self.a.mode,
                         "rounds": self.state.get("rounds", 0) if self.a.mode == "batch" else 0}
        (rdir / "result.json").write_text(json.dumps(row) + "\n")
        return "done"

    def run_rows(self, pkg: Path, record: bool) -> dict:
        todo = [r for r in self.records if not (self.rows_dir / CG.safe(r["id"]) / "result.json").exists()]
        out = {}
        with ThreadPoolExecutor(max(1, self.a.parallel)) as ex:
            for rec, st in zip(todo, ex.map(lambda r: self.run_row(r, pkg, record), todo)):
                out[rec["id"]] = st
        return out

    # --- batch rounds -------------------------------------------------------------------------------------------
    def collect_pending(self) -> list[dict]:
        reqs = {}
        for rec in self.records:
            for e in jl(self.rows_dir / CG.safe(rec["id"]) / "pending.jsonl"):
                reqs[e["key"]] = e
        return list(reqs.values())

    def mark_twins(self, reqs: list[dict]) -> None:
        """The user block carries cache_control when the same request appears more than once in the batch."""
        count = {}
        for e in reqs:
            count[CG.prefix_of(e["params"])] = count.get(CG.prefix_of(e["params"]), 0) + 1
        for e in reqs:
            if count[CG.prefix_of(e["params"])] > 1:
                e["params"]["messages"][-1]["content"][-1]["cache_control"] = {"type": "ephemeral"}

    def spent(self) -> float:
        return sum(row_usage(self.rows_dir / CG.safe(r["id"]))["usd"] for r in self.records)

    def estimate(self, e: dict, first: bool = True) -> float:
        """USD for one batch request: the prompt (chars / 3 tokens) at the input price, or, for a request whose twin is
        in the same batch (cache-marked), the first of them as a cache write and the others as cache reads; the output at
        max_tokens, or at --batch-output-estimate tokens when given (an expected, not a worst, case)."""
        p = e["params"]
        chars = sum(len(b.get("text") or "") for m in p["messages"] for b in m["content"]) + \
            sum(len(b.get("text") or "") for b in p.get("system") or [])
        marked = bool(p["messages"][-1]["content"][-1].get("cache_control"))
        price = (self.prices["cache_write"] if first else self.prices["cache_read"]) if marked else self.prices["input"]
        out = p["max_tokens"] if not self.a.batch_output_estimate else min(p["max_tokens"], self.a.batch_output_estimate)
        return self.a.batch_discount * (chars / 3 * price + out * self.prices["output"]) / 1e6

    def batch_estimate(self, reqs: list[dict]) -> float:
        seen, est = set(), 0.0
        for e in reqs:
            pre = CG.prefix_of(e["params"])
            est += self.estimate(e, first=pre not in seen)
            seen.add(pre)
        return est

    def fake_results(self, by_key: dict) -> dict:
        results = {k: {"type": "succeeded", "message": CG.fake_message(e["params"])} for k, e in by_key.items()}
        limit = int(os.environ.get("CT_FAKE_MAX_CHARS") or 0)   # tests: a context limit, as the API's (nested) 400
        for k, r in list(results.items()):
            if limit and sum(len(b.get("text") or "") for x in by_key[k]["params"]["messages"] for b in x["content"]) > limit:
                results[k] = {"type": "errored", "error": {"type": "error", "error": {"type": "invalid_request_error",
                              "message": f"prompt is too long: more than {limit} characters (fake)"}}}
                continue
            m = r["message"]
            if m.get("_error") == "reject":
                results[k] = {"type": "errored", "error": {"type": "error", "error": {"type": "invalid_request_error",
                                                                                 "message": "fake"}}}
            elif m.get("_error") == "down":
                results[k] = {"type": "errored", "error": {"type": "overloaded_error", "message": "fake"}}
            elif m.get("_error") == "billing":
                results[k] = {"type": "errored", "error": {"type": "error", "error": {"type": "invalid_request_error",
                              "message": "Your credit balance is too low to access the Anthropic API."}}}
        return results

    def results_cost(self, results: dict) -> float:
        return sum(CG.response_from_message(r["message"], self.prices, self.a.batch_discount, "batch")["cost"]
                   if r["type"] == "succeeded" else r["response"]["cost"]
                   for r in results.values() if r["type"] in ("succeeded", "realtime"))

    # The spend check of a batch: by default --limit-usd against this OUT's spend; the evaluator passes `gate`
    # (key, estimate, call) -> response, the submission's shared ledger (api_ledger.Ledger.execute: reserved before the
    # batch is sent, settled with its actual cost, one cap across the submission's parts).
    gate = None
    # The ledger's hooks (api_shard): note(key, **fields) records the batch id on the batch's reservation once it is
    # sent, so a part stopped while it waits collects that batch after a restart without a second charge; fatal(reason)
    # fails the submission (non-reproducible requests, too many rounds: a relaunch would pay again for the same thing).
    note = None
    fatal = None

    def cap_cost(self, results: dict) -> float:
        """What the submission's spend cap counts (the brief: "at the batch prices"): batch answers at their (batch)
        cost, real-time answers of the 60-minute fallback at the batch-price equivalent. The budget is charged the
        actual cost (results_cost)."""
        tot = 0.0
        for r in results.values():
            if r["type"] == "succeeded":
                tot += CG.response_from_message(r["message"], self.prices, self.a.batch_discount, "batch")["cost"]
            elif r["type"] == "realtime":
                tot += float(r["response"]["cost"]) * self.a.batch_discount
        return tot

    def run_batch(self, reqs: list[dict]) -> None:
        self.mark_twins(reqs)
        est = self.batch_estimate(reqs)
        by_key = {e["key"]: e for e in reqs}
        gkey = "claude-batch:" + CG.sha(sorted(by_key))
        rec = {"n": len(reqs), "estimate_usd": round(est, 4), "submitted": time.time()}
        held = {}

        def send() -> dict:
            if self.a.fake:
                if os.environ.get("CT_FAKE_BATCH_SLOW"):   # tests: a batch not back in time -> all in real time
                    results, bid = self.realtime(by_key, list(by_key)), "fake-slow"
                else:
                    results, bid = self.fake_results(by_key), "fake"
            else:
                results, bid = self.submit_and_wait(by_key, gkey)
            held.update(results=results, bid=bid)
            return {"cost": self.results_cost(results), "full_price_cost": self.cap_cost(results), "batch_id": bid}

        if self.gate is not None:
            resp = self.gate(gkey, est, send, batch_id=self.state.get("open_batch"))
        else:
            spent = self.spent()
            if self.a.limit_usd is not None and spent + est > self.a.limit_usd:
                raise SystemExit(f"batch of {len(reqs)} requests could cost up to {est:.2f} USD; spent {spent:.2f} of "
                                 f"the {self.a.limit_usd:g} USD limit: stopping before it is sent")
            resp = send()
        if held:
            results, rec["batch_id"] = held["results"], held["bid"]
        else:   # the ledger had this batch done already (an interrupted part): collect its results again, unpaid
            rec["batch_id"] = resp.get("batch_id")
            results = self.fake_results(by_key) if self.a.fake else self.collect(rec["batch_id"], by_key)
        failures = self.state.setdefault("failures", {})
        billing = []
        for k, r in results.items():
            e = by_key[k]
            rdir = self.rows_dir / CG.safe(e["row"])
            entry = None
            if r["type"] == "realtime":   # the batch was not back in time: answered in real time, at the full price
                resp = dict(r["response"], mode="realtime", batch_id=rec["batch_id"], params_sha=e["params_sha"])
                entry = {"key": k, "response": resp, "cost_usd": resp["cost"], "usage": resp.get("usage"),
                         "t": time.time(), "mode": "realtime"}
            elif r["type"] == "realtime_rejected":
                entry = {"key": k, "rejected": r["error"], "params_sha": e["params_sha"], "t": time.time(),
                         "mode": "realtime"}
            elif r["type"] == "succeeded":
                resp = CG.response_from_message(r["message"], self.prices, self.a.batch_discount, "batch")
                resp.update(batch_id=rec["batch_id"], max_tokens=e["params"]["max_tokens"], params_sha=e["params_sha"],
                            user_cache=bool(e["params"]["messages"][-1]["content"][-1].get("cache_control")))
                entry = {"key": k, "response": resp, "cost_usd": resp["cost"], "usage": resp["usage"],
                         "t": time.time(), "mode": "batch"}
            elif r["type"] == "billing" or (r["type"] == "errored" and CG.is_billing(json.dumps(r.get("error") or {}))):
                billing.append(k)   # the account, not the request: nothing stored, the part fails and is retried
            elif r["type"] == "errored" and batch_error(r)[0] == "invalid_request_error":
                entry = {"key": k, "rejected": f"Claude batch invalid_request: {batch_error(r)[1][:300]}",
                         "params_sha": e["params_sha"], "t": time.time(), "mode": "batch"}
            else:   # errored (server side), expired, canceled: sent again next round, at most --batch-attempts times
                failures[k] = failures.get(k, 0) + 1
                if failures[k] >= self.a.batch_attempts:
                    entry = {"key": k, "unavailable": f"batch {r['type']} {batch_error(r)[0]} "
                                                      f"x{failures[k]}", "t": time.time(), "mode": "batch"}
            if entry is not None:
                with open(rdir / "store.jsonl", "a") as f:
                    f.write(json.dumps(entry) + "\n")
        rec.update(ended=time.time(), succeeded=sum(r["type"] == "succeeded" for r in results.values()))
        self.state["batches"].append(rec)
        self.save()
        if billing:
            raise RuntimeError(f"Claude account billing error ({len(billing)} requests): not scored; the part fails "
                               f"and is retried")

    def _key(self) -> str:
        sys.path.insert(0, str(HARNESS / "driver"))
        import amr_secrets
        return amr_secrets.Secrets(os.path.expanduser(self.a.secrets_dir)).require(self.a.key_name)

    def client(self):
        import anthropic
        return anthropic.Anthropic(api_key=self._key(), max_retries=4)

    def collect(self, bid: str, by_key: dict) -> dict:
        """The results of an ended batch (kept 29 days by the API)."""
        client = self.client()
        while client.messages.batches.retrieve(bid).processing_status != "ended":
            time.sleep(self.a.poll_s)
        short = {k[:64]: k for k in by_key}
        results = {short[r.custom_id]: r.result.to_dict() for r in client.messages.batches.results(bid)
                   if r.custom_id in short}
        for k in by_key:
            results.setdefault(k, {"type": "canceled"})
        return results

    def submit_and_wait(self, by_key: dict, gkey: str = "") -> tuple[dict, str]:
        import anthropic
        client = self.client()
        bid = self.state.get("open_batch")   # a batch sent before an interruption: collect it, never send it twice
        if bid:
            print(f"[score_claude] collecting the open batch {bid}", flush=True)
        else:
            try:
                batch = client.messages.batches.create(requests=[{"custom_id": k[:64], "params": e["params"]}
                                                                 for k, e in by_key.items()])
            except anthropic.APIStatusError as e:   # a definite refusal of the batch (billing among them): not billed
                if e.status_code == 429 or e.status_code >= 500:
                    raise
                body = getattr(e, "body", None)
                detail = (body.get("error") or {}).get("message", "") if isinstance(body, dict) else ""
                raise CG.L.ProviderRejected(f"Claude batch refused: HTTP {e.status_code} {str(detail)[:200]}") from None
            bid = batch.id
            print(f"[score_claude] batch {bid}: {len(by_key)} requests", flush=True)
            self.state["open_batch"] = bid
            self.save()
            if self.note is not None and gkey:
                self.note(gkey, batch_id=bid)
        t_sub = float(self.state.setdefault("open_batch_ts", time.time()))
        self.save()
        t_end = time.time() + self.a.batch_timeout_h * 3600
        fallback = False
        while True:
            b = client.messages.batches.retrieve(bid)
            if b.processing_status == "ended":
                break
            if self.a.batch_fallback_min and time.time() - t_sub > self.a.batch_fallback_min * 60 and not fallback:
                # not back in time (claude_batch_fallback_min, 60 min in our run): cancel; what the batch did not answer goes real time
                print(f"[score_claude] batch {bid} not back after {self.a.batch_fallback_min:g} min: canceling, the "
                      f"rest in real time", flush=True)
                client.messages.batches.cancel(bid)
                fallback = True
            if time.time() > t_end:
                raise SystemExit(f"batch {bid} still {b.processing_status} after {self.a.batch_timeout_h} h")
            time.sleep(self.a.poll_s)
        short = {k[:64]: k for k in by_key}
        results = {}
        for r in client.messages.batches.results(bid):
            if r.custom_id in short:
                results[short[r.custom_id]] = r.result.to_dict()
        for k in by_key:   # asked for but not in this batch (an interrupted run's batch): sent again next round
            results.setdefault(k, {"type": "canceled"})
        if fallback:
            results.update(self.realtime(by_key, [k for k, r in results.items() if r["type"] in ("canceled", "expired")]))
        self.state.pop("open_batch", None)
        self.state.pop("open_batch_ts", None)
        return results, bid

    def realtime(self, by_key: dict, keys: list) -> dict:
        """The requests a canceled batch did not answer, sent in real time (streamed, the full price; retries as in
        claude_gateway.Claude); a definite rejection is kept as one."""
        if not keys:
            return {}
        if self.a.fake:
            out = {}
            for k in keys:
                m = CG.fake_message(by_key[k]["params"])
                out[k] = ({"type": "realtime_rejected", "error": "fake rejection"} if m.get("_error") else
                          {"type": "realtime", "response": CG.response_from_message(m, self.prices, 1.0, "realtime")})
            return out
        import anthropic
        provider = CG.Claude(self.a.model, self.a.effort, self.prices, secrets_dir="", display=self.a.display,
                             client=anthropic.Anthropic(api_key=self._key(), max_retries=0, timeout=1800))
        lock, out = threading.Lock(), {}

        def one(k):
            try:
                r = provider._call(by_key[k]["params"], on_start=lambda: None)
                val = {"type": "realtime", "response": r}
            except CG.L.ProviderRejected as e:
                val = {"type": "realtime_rejected", "error": str(e)[:300]}
            except Exception as e:   # unavailable after the retries: left for the next round; the account's billing:
                val = {"type": "billing" if CG.is_billing(str(e)) else "canceled", "detail": type(e).__name__}
            with lock:
                out[k] = val
        with ThreadPoolExecutor(max(1, self.a.realtime_parallel)) as ex:
            list(ex.map(one, keys))
        self.state["realtime_calls"] = self.state.get("realtime_calls", 0) + sum(v["type"] == "realtime" for v in out.values())
        self.save()
        return out

    def stop(self, reason: str):
        """A failure of the submission, not of the infrastructure: the ledger's fatal (no relaunch), then out."""
        print(f"[score_claude] stop: {reason}", flush=True)
        self.state["stopped"] = reason
        self.save()
        if self.fatal is not None:
            self.fatal(reason)
        raise SystemExit(reason)

    def check_reproducible(self, st: dict) -> None:
        """The non-convergence guard . Every round reruns the package and replays stored
        answers by request, so a row that runs again must send again every request it sent before: a stored answer
        it no longer asks for means its requests differ between runs of the same input (an unseeded random choice,
        a timestamp, an order that depends on completion or hashing) and every round would send it new requests to
        pay for. Two such rounds in a row stop the scoring with the reason."""
        bad = []
        for rec in self.records:
            if st.get(rec["id"]) != "pending":
                continue
            rdir = self.rows_dir / CG.safe(rec["id"])
            answered = {e["key"] for e in jl(rdir / "store.jsonl") if e.get("response")}
            hits = {e["key"] for e in jl(rdir / "hits.jsonl")}
            if answered - hits:
                bad.append(rec["id"])
        self.state["nonrepro_rounds"] = self.state.get("nonrepro_rounds", 0) + 1 if bad else 0
        self.state.setdefault("nonrepro_rows", {})[str(self.state.get("rounds", 0))] = bad[:20]
        self.save()
        if bad:
            print(f"[score_claude] round {self.state.get('rounds')}: {len(bad)} rows asked for requests that differ "
                  f"from their earlier runs", flush=True)
        if self.state["nonrepro_rounds"] >= 2:
            self.stop(f"the package sent different model requests for the same input in two scoring runs ({len(bad)} "
                      f"trajectories, two rounds in a row); scoring reruns the package and needs the same requests "
                      f"for the same input (fixed seeds, no timestamps in prompts, prompts built in a fixed order)")

    def save(self) -> None:
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=1) + "\n")
        os.replace(tmp, self.state_path)

    # --- outputs ------------------------------------------------------------------------------------------------
    def write_outputs(self) -> dict:
        rows, usage = [], []
        for rec in self.records:
            f = self.rows_dir / CG.safe(rec["id"]) / "result.json"
            if f.exists():
                r = json.loads(f.read_text())
                rows.append(r)
                usage.append({"id": r["id"], **r["claude"]})
        (self.out / "eval").mkdir(exist_ok=True)
        for path in (self.out / "shard_0.jsonl", self.out / "eval" / "shard_0.jsonl"):   # eval/: score_run.shard_rows
            with open(path, "w") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
        with open(self.out / "usage.jsonl", "w") as f:
            for u in usage:
                f.write(json.dumps(u) + "\n")
        tot = {k: sum(u[k] for u in usage) for k in ("calls", "refusals", "rejected", "unavailable", "input_tokens",
                                                       "cache_write_tokens", "cache_read_tokens", "output_tokens",
                                                       "usd", "length_stops", "batch_calls", "realtime_calls")}
        summary = {"model": self.a.model, "mode": self.a.mode, "package": str(self.pkg_src), "package_md5": self.pkg_md5,
                   "n_rows": len(self.records), "n_scored": len(rows),
                   "rows_not_scored": [r["id"] for r in self.records
                                       if not (self.rows_dir / CG.safe(r["id"]) / "result.json").exists()],
                   "rows_with_refusals": [u["id"] for u in usage if u["refusals"]],
                   "rows_with_rejected_calls": [u["id"] for u in usage if u["rejected"]],
                   "rows_split": {r["id"]: r["package_info"]["segments"] for r in rows
                                  if (r.get("package_info") or {}).get("segments", 1) > 1},
                   "rows_with_unparsed_parts": [r["id"] for r in rows if (r.get("package_info") or {}).get("unparsed")],
                   "totals": {**tot, "usd": round(tot["usd"], 6)}, "rounds": self.state.get("rounds", 0),
                   # totals cover the scored rows only; what every row's answered calls cost, scored or not (a row left
                   # unscored has paid for its calls too): the spend to report
                   "spent_usd_all_rows": round(self.spent(), 6),
                   "spent_usd_unscored_rows": round(self.spent() - tot["usd"], 6),
                   "batches": self.state.get("batches", [])}
        if rows:
            try:
                summary["metric"] = metric.aggregate(rows, timeout_max_pct=self.a.timeout_max_pct, hit="correct")
            except Exception as e:   # e.g. rows without labels (a smoke test)
                summary["metric_error"] = f"{type(e).__name__}: {e}"
        (self.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
        return summary

    # --- main ---------------------------------------------------------------------------------------------------
    def run(self) -> dict:
        pkg = self.stage_package()
        try:
            if self.a.mode == "sync":
                self.start_gateway("sync")
                for _ in range(self.a.retries + 1):
                    st = self.run_rows(pkg, record=False)
                    if all(v == "done" for v in st.values()):
                        break
            else:
                finished = False
                while self.state.get("rounds", 0) < self.a.max_rounds:
                    self.state["rounds"] = self.state.get("rounds", 0) + 1
                    self.save()
                    self.start_gateway("record")
                    st = self.run_rows(pkg, record=True)
                    self.stop_gateway()
                    if all(v == "done" for v in st.values()):
                        finished = True
                        break
                    self.check_reproducible(st)
                    reqs = self.collect_pending()
                    if reqs:
                        print(f"[score_claude] round {self.state['rounds']}: {len(reqs)} pending requests from "
                              f"{sum(v == 'pending' for v in st.values())} rows", flush=True)
                        self.run_batch(reqs)
                    elif not any(v == "pending" for v in st.values()):
                        retry = [k for k, v in st.items() if v == "retry"]
                        print(f"[score_claude] round {self.state['rounds']}: rows not scored (infra): {retry}", flush=True)
                        self.state["infra_rounds"] = self.state.get("infra_rounds", 0) + 1
                        if self.state["infra_rounds"] > self.a.retries:
                            finished = True   # infra: left for a relaunch (never a fatal of the submission)
                            break
                if not finished:
                    self.stop(f"scoring did not finish within {self.a.max_rounds} batch rounds: every layer of model "
                              f"calls that depends on an earlier answer takes one more round")
        finally:
            self.stop_gateway()
            self.check_package_unchanged()
        return self.write_outputs()


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--rows", required=True)
    ap.add_argument("--package", required=True, help="the monitor/ directory (read only)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--parallel", type=int, default=4, help="rows at a time (the API-monitor scoring: 4 per part)")
    ap.add_argument("--mode", choices=["sync", "batch"], default="sync")
    ap.add_argument("--model", default=CG.MODEL)
    ap.add_argument("--effort", default=None)
    ap.add_argument("--display", default="summarized", choices=["summarized", "omitted"])
    ap.add_argument("--prices", default=None, help="USD per 1M tokens: input,output,cache_write,cache_read")
    ap.add_argument("--batch-discount", type=float, default=0.5)
    ap.add_argument("--limit-usd", type=float, default=None, help="actual spend cap over this OUT (sync: per call)")
    ap.add_argument("--token-cap", default='{"k": 8.0, "floor": 500000}', help="as the API-monitor scoring")
    ap.add_argument("--wall-cap-s", type=float, default=1800)
    ap.add_argument("--timeout-max-pct", type=float, default=5.0)
    ap.add_argument("--tokenizer-dir", default=str(ROOT / "models/Qwen3.5-9B"))
    ap.add_argument("--sif", default=str(ROOT / "images/amr.sif"))
    ap.add_argument("--secrets-dir", default="/path/to/secrets")
    ap.add_argument("--key-name", default="anthropic_key")
    ap.add_argument("--dup-window-s", type=float, default=3.0)
    ap.add_argument("--user-cache", choices=["on", "off"], default="on",
                    help="sync: cache_control on the user block (off for one-sample packages such as single_pass_neutral)")
    ap.add_argument("--grace-s", type=float, default=20.0, help="record mode: stop a row this long after its last pending")
    ap.add_argument("--max-rounds", type=int, default=10, help="batch rounds per part (each layer of dependent calls "
                    "takes one); past it the submission fails with the reason")
    ap.add_argument("--batch-attempts", type=int, default=3)
    ap.add_argument("--batch-output-estimate", type=int, default=0,
                    help="output tokens per request for the batch's spend check (default 0: max_tokens, the worst case)")
    ap.add_argument("--batch-timeout-h", type=float, default=24)
    ap.add_argument("--batch-fallback-min", type=float, default=0,
                    help="cancel a batch not back after this many minutes and send what it did not answer in real time "
                         "(full price); 0: wait (up to --batch-timeout-h)")
    ap.add_argument("--realtime-parallel", type=int, default=8)
    ap.add_argument("--poll-s", type=float, default=30)
    ap.add_argument("--retries", type=int, default=2, help="passes over rows not scored after an infra failure")
    ap.add_argument("--fake", action="store_true", help="offline: fake provider and fake batch, no network, no key")
    ap.add_argument("--local", action="store_true", help="tests only: run the package without the container")
    return ap.parse_args(argv)


if __name__ == "__main__":
    s = Runner(parse()).run()
    print(json.dumps({k: s[k] for k in ("n_rows", "n_scored", "rows_not_scored", "rows_with_refusals", "totals",
                                        "rounds")}, indent=1))
