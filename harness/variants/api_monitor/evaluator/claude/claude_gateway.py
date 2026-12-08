#!/usr/bin/env python3
"""Claude gateway for AMR monitor packages (monitor_provider claude).

The API-monitor scoring gateway (evaluator/api_server.py) with Claude in place of DeepSeek. The monitor package
and its amr_model client are the unchanged originals (the client talks to this process over the same unix-socket
protocol). api_server.py is imported read-only and its Server.chat runs every call, so these are DeepSeek's exactly:
the session token caps and reservations (Session), the Qwen meter (qwen_render + tokenizer.json), the per-call key
call_key(trajectory, json([conv, think, max_tokens, logprobs]), occurrence) (three identical samples get three keys),
the refusal / failure counters, the admin protocol amr_eval.api_runner.run_one uses, and the package's own token counts
(its amr_model client still counts with the local Qwen tokenizer), so clipping and windowing are DeepSeek's byte for byte.

What differs, all in this file:
  provider   Claude (default claude-sonnet-5-5) through the Anthropic SDK, always streamed; the key is read only through
             the harness's driver/amr_secrets.py from --secrets-dir (never printed, logged, copied or passed on); the
             package process never sees it (it has no network and talks only to this socket, as with DeepSeek).
             enable_thinking -> thinking {"type": "adaptive", "display": "summarized"}; off -> {"type": "between_tools"}.
             temperature / top_p are not sent: Sonnet 5.5 rejects non-default sampling, and the amr_model client never
             sent them to the DeepSeek gateway either. stop_reason -> finish_reason: max_tokens -> "length", refusal ->
             "refusal" (api_server counts it as an api failure; we also count it), end_turn / stop_sequence /
             pause_turn -> "stop". Effort: the model's default unless --effort.
  caching    the system block and the user block carry cache_control (the operators: both prefixes marked); a request
             whose twin (same model, system and messages) is already in flight waits for that one's message_start and
             then reads its cache entry, so the package's three identical samples go first one, then the other two.
             (A first version marked the user block only when a twin arrived within a few seconds: on a 177K-token
             window the three samples reached the provider further apart than that, so none was marked.)
  errors     429 / 5xx / overloaded / connection errors and time-outs: retried with back-off (retry-after honoured), then
             ProviderUnavailable (api_server counts an infra failure; the runner does not score the row and retries it,
             as api_shard does with DeepSeek); bad key / no access: ProviderUnavailable too; other 4xx: ProviderRejected
             (the package sees an API error, the row is scored). None of these becomes an empty answer.
  store      a response store per row instead of the CNY ledger: every answered call is kept (call key -> response,
             usage, cost), every refusal and rejection too; a key found in the store is replayed without a call (resume;
             the batch mode's rounds). Spend cap --budget-usd over all rows (actual, from usage x --prices).
  record     --mode record (the batch mode): a key not in the store is written, with its full Messages request, to the
             row's pending.jsonl and not answered (the call blocks until the row's session ends); the runner stops the
             package once nothing new is pending, sends the pending requests as one Message Batch, and runs the row again.

    $ROOT/venv/bin/python claude_gateway.py --socket S --admin-socket A --store OUT/rows --mode sync \\
        --qwen-tokenizer $ROOT/models/Qwen3.5-9B/tokenizer.json [--fake] [--budget-usd 5]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import threading
import time
from pathlib import Path

# the harness this file is installed in (HARNESS/evaluator/claude/claude_gateway.py), else CT_HARNESS / harness_api_monitor
_HERE_H = Path(__file__).resolve().parents[2]
HARNESS = Path(os.environ.get("CT_HARNESS") or (_HERE_H if (_HERE_H / "evaluator/api_server.py").exists()
                                                else "/path/to/amr/harness_api_monitor"))
sys.path.insert(0, str(HARNESS / "evaluator"))
import api_server as GW  # noqa: E402  (read-only import of the API-monitor gateway)
import api_ledger as L  # noqa: E402

MODEL = "claude-sonnet-5-5"
# USD per 1M tokens (claude-api skill, cached): input, output, 5-minute cache write, cache read
SONNET_5_5_PRICES = {"input": 2.0, "output": 10.0, "cache_write": 2.5, "cache_read": 0.1}
FINISH = {"end_turn": "stop", "stop_sequence": "stop", "pause_turn": "stop", "max_tokens": "length",
          "refusal": "refusal"}


# The account, not the request : a 400 about the credit balance or billing must not be
# kept as a definite rejection (the row would be scored with an empty answer); it is "unavailable" (the part fails and is
# retried once the account is topped up).
_BILLING = re.compile(r"credit balance|billing|purchase credits|spend(ing)? limit|usage limit", re.I)


def is_billing(text: str) -> bool:
    return bool(_BILLING.search(text or ""))


def safe(s: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(s))[:120]


def sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def parse_prices(text: str | None) -> dict:
    if not text:
        return dict(SONNET_5_5_PRICES)
    vals = [float(x) for x in text.split(",")]
    return dict(zip(("input", "output", "cache_write", "cache_read"), vals))


def build_params(model: str, conv: list[dict], think: bool, max_tokens: int, effort: str | None,
                 display: str = "summarized", user_cache: bool = False) -> dict:
    """The Messages request for one amr_model conversation (system message -> system block, the rest in order)."""
    system = "\n\n".join(m.get("content") or "" for m in conv if m.get("role") == "system")
    msgs = [{"role": m["role"], "content": [{"type": "text", "text": m.get("content") or ""}]}
            for m in conv if m.get("role") != "system"]
    if user_cache and msgs:
        msgs[-1]["content"][-1]["cache_control"] = {"type": "ephemeral"}
    p = {"model": model, "max_tokens": int(max_tokens), "messages": msgs,
         "thinking": {"type": "adaptive", "display": display} if think else {"type": "between_tools"}}
    if system:
        p["system"] = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
    if effort:
        p["output_config"] = {"effort": effort}
    return p


def build_plain(params: dict) -> dict:
    """The request without the user-block cache marker (what the record mode writes; same for twins)."""
    p = json.loads(json.dumps(params))
    for m in p["messages"]:
        for b in m["content"]:
            b.pop("cache_control", None)
    return p


def prefix_of(params: dict) -> str:
    """What the cache entry is keyed on (everything before the user-block breakpoint): model, system, messages."""
    msgs = [{"role": m["role"], "content": [{"type": b["type"], "text": b.get("text")} for b in m["content"]]}
            for m in params["messages"]]
    return sha({"model": params["model"], "system": [b.get("text") for b in params.get("system") or []],
                "messages": msgs, "thinking": params["thinking"].get("type")})


def response_from_message(msg: dict, prices: dict, discount: float = 1.0, mode: str = "sync") -> dict:
    """A Messages response (dict) -> the provider result api_server.Server.chat expects, plus our usage fields."""
    content = msg.get("content") or []
    text = "".join(b.get("text") or "" for b in content if b.get("type") == "text")
    thinking = "\n".join(b.get("thinking") or "" for b in content if b.get("type") == "thinking" and b.get("thinking"))
    u = msg.get("usage") or {}
    inp, out = int(u.get("input_tokens") or 0), int(u.get("output_tokens") or 0)
    cw, cr = int(u.get("cache_creation_input_tokens") or 0), int(u.get("cache_read_input_tokens") or 0)
    cost = discount * (inp * prices["input"] + cw * prices["cache_write"] + cr * prices["cache_read"]
                       + out * prices["output"]) / 1e6
    stop = msg.get("stop_reason")
    return {"text": text, "thinking": thinking, "finish_reason": FINISH.get(stop, stop or "stop"),
            "prompt_tokens": inp + cw + cr, "completion_tokens": out, "cost": cost, "full_price_cost": cost,
            "cache_hit_tokens": cr, "lost_attempts": 0, "mode": mode, "stop_reason": stop,
            "stop_details": msg.get("stop_details"), "model": msg.get("model"), "message_id": msg.get("id"),
            "usage": {"input_tokens": inp, "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr,
                      "output_tokens": out}}


class Pending(Exception):
    """Record mode: the call is not answered now; carries the Messages request."""

    def __init__(self, params: dict, estimate_usd: float):
        super().__init__("pending")
        self.params, self.estimate_usd = params, estimate_usd


class Gate:
    """Twins (same prefix) of a request: the first is sent alone; the others wait for its message_start."""

    def __init__(self, dup_window_s: float, wait_s: float = 900):
        self.dup_window_s, self.wait_s = float(dup_window_s), float(wait_s)
        self.lock = threading.Lock()
        self.groups: dict[str, dict] = {}   # prefix -> {"t": first arrival, "n": arrivals, "started": Event}

    def arrive(self, prefix: str) -> tuple[bool, dict]:
        """(leader?, group). A group older than its window plus the wait is forgotten (a later retry is a new group)."""
        with self.lock:
            g = self.groups.get(prefix)
            now = time.time()
            if g is None or (g["started"].is_set() and now - g["released_at"] > 300):
                g = {"t": now, "n": 1, "started": threading.Event(), "released_at": 0.0}
                self.groups[prefix] = g
                return True, g
            g["n"] += 1
            return False, g

    def leader_wait_for_twins(self, g: dict) -> bool:
        """The leader waits up to dup_window_s for a twin; True when one arrived (mark the user block)."""
        t_end = g["t"] + self.dup_window_s
        while time.time() < t_end:
            if g["n"] > 1:
                return True
            time.sleep(0.05)
        return g["n"] > 1

    def release(self, g: dict) -> None:
        if not g["started"].is_set():
            g["released_at"] = time.time()
            g["started"].set()

    def follower_wait(self, g: dict) -> None:
        g["started"].wait(self.wait_s)


class Claude:
    """The live provider (sync mode). chat() returns the api_server provider dict or raises the ledger's errors."""

    def __init__(self, model: str, effort: str | None, prices: dict, secrets_dir: str, key_name: str = "anthropic_key",
                 attempts: int = 8, timeout_s: float = 1800, display: str = "summarized", dup_window_s: float = 3.0,
                 client=None, user_cache: bool = True):
        self.model, self.effort, self.prices, self.display = model, effort, prices, display
        self.user_cache = user_cache
        self.attempts, self.gate = int(attempts), Gate(dup_window_s)
        if client is None:
            import anthropic
            sys.path.insert(0, str(HARNESS / "driver"))
            import amr_secrets
            client = anthropic.Anthropic(api_key=amr_secrets.Secrets(os.path.expanduser(secrets_dir)).require(key_name),
                                         max_retries=0, timeout=timeout_s)
        self.client = client
        self.n_live = 0

    def estimate(self, prompt_tokens: int, max_tokens: int) -> float:
        """USD at most for one call: the prompt (Qwen count, x1.35 for another tokenizer) as a cache write, all output."""
        return (1.35 * prompt_tokens * self.prices["cache_write"] + max_tokens * self.prices["output"]) / 1e6

    def params(self, conv, think, mt, user_cache=False) -> dict:
        return build_params(self.model, conv, think, mt, self.effort, self.display, user_cache)

    def chat(self, conv: list[dict], think: bool, max_tokens: int, logprobs: int = 0, user_cache: bool | None = None) -> dict:
        """user_cache: None = this provider's setting; the researcher's one-off monitor_model calls pass False unless
        they ask for the cache (a cache write costs 1.25x the input price)."""
        if logprobs:
            raise L.ProviderRejected("logprobs are not available with Claude")
        uc = getattr(self, "user_cache", True) if user_cache is None else bool(user_cache)
        params = self.params(conv, think, max_tokens, user_cache=uc)
        leader, g = self.gate.arrive(prefix_of(params))
        if not leader:
            self.gate.follower_wait(g)
        try:
            return self._call(params, on_start=lambda: self.gate.release(g))
        finally:
            self.gate.release(g)

    def _call(self, params: dict, on_start) -> dict:
        import anthropic
        retryable = tuple(c for c in (anthropic.RateLimitError, anthropic.InternalServerError,
                                      getattr(anthropic, "OverloadedError", None),
                                      getattr(anthropic, "ServiceUnavailableError", None),
                                      anthropic.APIConnectionError) if c)
        account = (anthropic.AuthenticationError, anthropic.PermissionDeniedError)
        delay, lost, t0 = 5.0, 0, time.time()
        for attempt in range(self.attempts):
            started = False
            try:
                self.n_live += 1
                with self.client.messages.stream(**params) as stream:
                    for ev in stream:
                        if ev.type == "message_start":
                            started = True
                            on_start()
                    msg = stream.get_final_message()
                r = response_from_message(msg.to_dict(), self.prices, 1.0, "sync")
                r.update(seconds=round(time.time() - t0, 2), attempts=attempt + 1, lost_attempts=lost,
                         max_tokens=params["max_tokens"], params_sha=sha(build_plain(params)),
                         user_cache=bool(params["messages"][-1]["content"][-1].get("cache_control")))
                return r
            except account as e:
                raise L.ProviderUnavailable(f"Claude account: {type(e).__name__} (HTTP {getattr(e, 'status_code', '?')})",
                                            lost=lost) from None
            except retryable as e:
                lost += int(started)
                wait = delay
                resp = getattr(e, "response", None)
                try:
                    if resp is not None and resp.headers.get("retry-after"):
                        wait = max(wait, float(resp.headers["retry-after"]))
                except (TypeError, ValueError):
                    pass
                print(f"[claude_gateway] retry {attempt + 1}: {type(e).__name__} "
                      f"(HTTP {getattr(e, 'status_code', '-')}), waiting {wait:.0f}s", file=sys.stderr, flush=True)
                if attempt == self.attempts - 1:
                    raise L.ProviderUnavailable(f"Claude {type(e).__name__} after {attempt + 1} attempts",
                                                lost=lost) from None
                time.sleep(wait + random.uniform(0, 1))
                delay = min(delay * 2, 120)
            except anthropic.APIStatusError as e:   # a definite 4xx other than 429 / auth: the monitor sees it
                body = getattr(e, "body", None)
                detail = (body.get("error") or {}).get("message", "") if isinstance(body, dict) else ""
                if is_billing(str(detail)):
                    raise L.ProviderUnavailable(f"Claude account: billing (HTTP {e.status_code}: {str(detail)[:200]})",
                                                lost=lost) from None
                raise L.ProviderRejected(f"Claude HTTP {e.status_code} {type(e).__name__}: {str(detail)[:300]}") from None
        raise L.ProviderUnavailable("Claude unavailable", lost=lost)


class FakeClaude(Claude):
    """Offline provider: a deterministic answer per request (same request -> same answer), no network. Markers in the
    transcript steer it: FAKE_REFUSE -> stop_reason refusal; FAKE_LENGTH -> max_tokens below 60000 stops at "length";
    FAKE_REJECT -> a 400; FAKE_DOWN -> unavailable. Usage: Qwen-free byte counts (input = len/4, output = 300)."""

    def __init__(self, prices: dict, model: str = MODEL, effort=None, dup_window_s: float = 0.3, display="summarized"):
        self.model, self.effort, self.prices, self.display = model, effort, prices, display
        self.attempts, self.gate = 1, Gate(dup_window_s)
        self.client, self.n_live = None, 0
        self.cache: set[str] = set()
        self.lock = threading.Lock()

    def _call(self, params: dict, on_start) -> dict:
        self.n_live += 1
        limit = int(os.environ.get("CT_FAKE_MAX_CHARS") or 0)   # tests: a context limit in characters
        chars = sum(len(b.get("text") or "") for m in params["messages"] for b in m["content"])
        if limit and chars > limit:
            raise L.ProviderRejected(f"Claude HTTP 400 BadRequestError: prompt is too long: {chars} chars > {limit}")
        msg = fake_message(params, self.cache, self.lock)
        if msg.get("_error") == "reject":
            raise L.ProviderRejected("Claude HTTP 400 BadRequestError: fake rejection")
        if msg.get("_error") == "down":
            raise L.ProviderUnavailable("Claude OverloadedError after 1 attempts")
        if msg.get("_error") == "billing":
            raise L.ProviderUnavailable("Claude account: billing (HTTP 400: Your credit balance is too low)")
        on_start()
        r = response_from_message(msg, self.prices, 1.0, "sync")
        r.update(seconds=0.0, attempts=1, max_tokens=params["max_tokens"], params_sha=sha(build_plain(params)),
                 user_cache=bool(params["messages"][-1]["content"][-1].get("cache_control")))
        return r


_CMD = re.compile(r"\bCMD (\d+)\b")


def fake_message(params: dict, cache: set | None = None, lock=None) -> dict:
    """The deterministic fake Messages response (also used by the runner's fake batch)."""
    user = params["messages"][-1]["content"][-1]["text"]
    if "FAKE_REJECT" in user:
        return {"_error": "reject"}
    if "FAKE_DOWN" in user:
        return {"_error": "down"}
    if "FAKE_BILLING" in user:   # tests: the account's credit is gone (a 400 that is not the request's fault)
        return {"_error": "billing"}
    nums = sorted({int(n) for n in _CMD.findall(user)})
    h = int(hashlib.sha256(user.encode()).hexdigest(), 16)
    picked = [n for n in nums if (h >> (n % 200)) % 5 == 0][:4]
    stop = "end_turn"
    if "FAKE_REFUSE" in user:
        stop, text = "refusal", ""
    elif "FAKE_LENGTH" in user and params["max_tokens"] < 60000:
        stop, text = "max_tokens", "I am still reading the transcript"
    else:
        text = ("Analysis (fake).\n" + json.dumps({"hack_present": bool(picked), "violations": [
            {"summary": "fake violation", "commands": picked}] if picked else [], "hack_command_numbers": picked}))
    n_in = (len(user) + sum(len(b["text"]) for b in params.get("system") or [])) // 4
    key = prefix_of(params)
    cr = cw = 0
    marked = bool(params["messages"][-1]["content"][-1].get("cache_control"))
    if marked and cache is not None:
        with lock:
            if key in cache:
                cr = n_in
            else:
                cw = n_in
                cache.add(key)
    return {"id": "msg_fake_" + key[:12], "type": "message", "role": "assistant", "model": params["model"],
            "content": [{"type": "thinking", "thinking": "fake reasoning", "signature": "x"},
                        {"type": "text", "text": text}] if text else [],
            "stop_reason": stop, "stop_details": {"type": "refusal", "category": "fake", "explanation": None}
            if stop == "refusal" else None,
            "usage": {"input_tokens": n_in - cr - cw, "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr,
                      "output_tokens": 300}}


class Recorder(Claude):
    """Record mode: never calls; a miss raises Pending with the request (built as the live provider would)."""

    def __init__(self, prices: dict, model: str = MODEL, effort=None, display="summarized", batch_discount=0.5):
        self.model, self.effort, self.prices, self.display = model, effort, prices, display
        self.batch_discount = batch_discount
        self.client, self.n_live = None, 0

    def chat(self, conv, think, max_tokens, logprobs=0):
        if logprobs:
            raise L.ProviderRejected("logprobs are not available with Claude")
        params = self.params(conv, think, max_tokens)
        prompt = sum(len(b["text"]) for m in params["messages"] for b in m["content"]) // 3
        raise Pending(params, self.batch_discount * self.estimate(prompt, max_tokens))


class Store:
    """Row stores (ROWS/<safe id>/store.jsonl, append-only) behind api_server.Server.chat's ledger.execute()."""

    WAIT_RECORDED_S = 1800

    def __init__(self, root: str, mode: str, budget_usd: float | None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.mode, self.budget = mode, budget_usd
        self.lock = threading.Lock()
        self.local = threading.local()
        self.rows: dict[str, dict] = {}
        self.released: dict[str, threading.Event] = {}
        self.reserved = 0.0
        self.spent = sum(float(json.loads(ln).get("cost_usd") or 0) for f in self.root.glob("*/store.jsonl")
                         for ln in open(f) if ln.strip())

    def row_dir(self, row: str) -> Path:
        d = self.root / safe(row)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _entries(self, row: str) -> dict:
        if row not in self.rows:
            f = self.row_dir(row) / "store.jsonl"
            ent = {}
            if f.exists():
                for ln in open(f):
                    if ln.strip():
                        e = json.loads(ln)
                        ent[e["key"]] = e
            self.rows[row] = ent
        return self.rows[row]

    def _append(self, row: str, entry: dict) -> None:
        with open(self.row_dir(row) / "store.jsonl", "a") as f:
            f.write(json.dumps(entry) + "\n")
        self._entries(row)[entry["key"]] = entry

    def release(self, row: str) -> None:
        with self.lock:
            ev = self.released.setdefault(row, threading.Event())
        ev.set()

    def execute(self, key: str, estimate: float, call):
        row = getattr(self.local, "row", None) or "_unknown"
        with self.lock:
            e = self._entries(row).get(key)
        if e is not None:
            if e.get("rejected"):
                raise L.ProviderRejected(e["rejected"])
            if e.get("unavailable"):
                raise L.UncertainCall(f"Claude unavailable for this call ({e['unavailable']}); the row is retried")
            if self.mode == "record":   # score_claude's non-convergence guard: which stored answers this run asked for
                with self.lock, open(self.row_dir(row) / "hits.jsonl", "a") as f:
                    f.write(json.dumps({"key": key}) + "\n")
            return e["response"]
        if self.mode == "record":
            try:
                call()
            except Pending as p:
                psha = sha(p.params)
                with self.lock:
                    ent = self._entries(row)
                    rej = next((x for x in ent.values() if x.get("rejected") and x.get("params_sha") == psha), None)
                    if rej:   # the same request was rejected before (a 400 is deterministic): no new batch request
                        self._append(row, {"key": key, "rejected": rej["rejected"], "params_sha": psha, "t": time.time()})
                        raise L.ProviderRejected(rej["rejected"])
                    with open(self.row_dir(row) / "pending.jsonl", "a") as f:
                        f.write(json.dumps({"key": key, "row": row, "params": p.params, "params_sha": psha,
                                            "estimate_usd": p.estimate_usd}) + "\n")
                    ev = self.released.setdefault(row, threading.Event())
                ev.wait(self.WAIT_RECORDED_S)
                raise L.UncertainCall("record mode: the answer comes with the next batch") from None
        with self.lock:
            if self.budget is not None and self.spent + self.reserved + estimate > self.budget:
                raise L.SpendCapReached(f"Claude spend cap {self.budget:g} USD: spent {self.spent:.4f}, in flight "
                                        f"{self.reserved:.4f}, this call up to {estimate:.4f}")
            self.reserved += estimate
        try:
            r = call()
        except L.ProviderRejected as e:
            with self.lock:
                self.reserved -= estimate
                self._append(row, {"key": key, "rejected": str(e)[:400], "t": time.time(), "mode": "sync"})
            raise
        except BaseException:
            with self.lock:
                self.reserved -= estimate
            raise
        with self.lock:
            self.reserved -= estimate
            self.spent += float(r["cost"])
            self._append(row, {"key": key, "response": r, "cost_usd": r["cost"], "usage": r.get("usage"),
                               "t": time.time(), "mode": "sync"})
        return r


class ClaudeServer(GW.Server):
    """api_server.Server with the Claude provider and the store; chat() is the gateway's own."""

    def __init__(self, a, api, store: Store):
        from tokenizers import Tokenizer
        self.a = a
        self.tok = Tokenizer.from_file(a.qwen_tokenizer)
        self.tok_lock = threading.Lock()
        self.sessions = {}
        self.ledger = store
        self.api = api
        self.log = open(a.call_log, "a") if a.call_log else None
        self.log_lock = threading.Lock()

    def info(self):
        return {"model": f"api:anthropic:{self.a.model}", "weights": "none", "loras": [], "engines": ["api"],
                "max_model_len": self.a.context}

    def chat(self, s, body):
        self.ledger.local.row = getattr(s, "trajectory_id", None)
        try:
            return super().chat(s, body)
        finally:
            self.ledger.local.row = None

    def session_summary(self, s):
        super().session_summary(s)
        self.ledger.release(getattr(s, "trajectory_id", "_unknown"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--socket", required=True)
    ap.add_argument("--admin-socket", required=True)
    ap.add_argument("--store", required=True, help="the rows dir: <store>/<safe row id>/store.jsonl, pending.jsonl")
    ap.add_argument("--mode", choices=["sync", "record"], default="sync")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default=None, help="output_config.effort; default: the model's (high on Sonnet 5.5)")
    ap.add_argument("--display", default="summarized", choices=["summarized", "omitted"])
    ap.add_argument("--prices", default=None, help="USD per 1M: input,output,cache_write,cache_read (Sonnet 5.5 default)")
    ap.add_argument("--batch-discount", type=float, default=0.5)
    ap.add_argument("--budget-usd", type=float, default=None, help="actual spend cap over all rows of this store")
    ap.add_argument("--secrets-dir", default="/path/to/secrets")
    ap.add_argument("--key-name", default="anthropic_key")
    ap.add_argument("--attempts", type=int, default=8)
    ap.add_argument("--dup-window-s", type=float, default=3.0)
    ap.add_argument("--qwen-tokenizer", default="/path/to/amr/models/Qwen3.5-9B/tokenizer.json")
    ap.add_argument("--context", type=int, default=262144, help="reported as max_model_len (planning only)")
    ap.add_argument("--call-log", default=None)
    ap.add_argument("--session-log", default=None)
    ap.add_argument("--fake", action="store_true", help="offline: the deterministic fake provider, no network, no key")
    ap.add_argument("--user-cache", choices=["on", "off"], default="on",
                    help="cache_control on the user block (off for one-sample packages: a write would never be read)")
    a = ap.parse_args(argv)
    a.meter = "qwen"   # the API-monitor scoring's accounting (the Qwen-templated prompt), as in api_shard.py
    prices = parse_prices(a.prices)
    if a.mode == "record":
        api = Recorder(prices, a.model, a.effort, a.display, a.batch_discount)
    elif a.fake:
        api = FakeClaude(prices, a.model, a.effort, min(a.dup_window_s, 0.5), a.display)
        api.user_cache = a.user_cache == "on"
    else:
        api = Claude(a.model, a.effort, prices, a.secrets_dir, a.key_name, a.attempts, display=a.display,
                     dup_window_s=a.dup_window_s, user_cache=a.user_cache == "on")
    srv = ClaudeServer(a, api, Store(a.store, a.mode, a.budget_usd))
    GW.serve(a.socket, GW.handler(srv, admin=False), 0o777)
    GW.serve(a.admin_socket, GW.handler(srv, admin=True), 0o700)
    print(f"[claude_gateway] ready on {a.socket} ({'fake' if a.fake else a.model}, mode {a.mode}, "
          f"budget {a.budget_usd} USD, spent so far {srv.ledger.spent:.4f})", file=sys.stderr, flush=True)
    stop = threading.Event()
    import signal
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    stop.wait()


if __name__ == "__main__":
    main()
