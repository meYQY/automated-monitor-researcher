"""An OpenAI brain (config brain.provider: openai): the same iteration contract as agent.Agent (the Sonnet loop) and
agent_deepseek.DeepSeekAgent, over OpenAI's Responses API (POST /v1/responses), the API OpenAI recommends for
tool-using agents (function calling with GPT-6.1 Sol is offered there only, not on chat completions).

Decided by the authors for an earlier round, a model comparison against an earlier round (Sonnet 5.5).
- Request: model; instructions = the rendered briefing (stable, so it is the cached prefix); input = this session's
  items; the same tools as function tools (agent_deepseek.openai_tools in the Responses shape, strict false: the
  schemas have optional fields); reasoning {effort, mode, summary, context} from config; include
  reasoning.encrypted_content; store false (stateless); max_output_tokens; server-side compaction
  (context_management, compact_threshold); prompt_cache_key. Key `openai_key` from the secrets dir (host only).
- Background mode: the response is created with background true and polled (GET /responses/{id}) until it leaves
  queued / in_progress, so a long max-effort or pro-mode turn never rides on one open HTTP connection. A failed poll
  is retried on the same response id (re-creating it would pay twice); only a failed, cancelled or vanished response
  is created again. With store false OpenAI deletes a background response about 10 minutes after it ends.
- History: every output item (reasoning with its encrypted content, messages, function calls, compaction) is passed
  back unchanged, followed by one function_call_output per call. When a response carries a compaction item, the items
  before it are dropped from later requests (OpenAI's compaction guide: it stands in for them).
- Logging: reasoning summaries -> {"type": "thinking"} blocks of the assistant content, function calls -> tool_use
  blocks, outputs -> one tool_result user turn per model turn, as for the other two brains (provider-independent
  analysis); compaction -> a `compaction` event.
- Accounting: usage.input_tokens split into uncached / cache reads (cached_tokens) / cache writes (cache_write_tokens,
  by TTL); output_tokens (reasoning included, also logged apart) at the configured USD prices (brain.prices_usd: the
  published Standard-tier prices); a request over the long-context threshold pays the long-context multipliers on the
  whole request. Charged to the brain's own budget line (Budget.charge_brain); a failed or cancelled response that
  reports usage is charged too.
- Same behaviour as the Sonnet loop: harness notices (as developer messages), the post-submit grace, idle nudges,
  end_iteration ends the session at once, a max_output_tokens cut never runs a tool call, content_filter and refusals
  go the refusal path, API errors retried with back-off for api_retry_minutes.
"""
from __future__ import annotations

import http.client
import json
import random
import time
import urllib.error
import urllib.request

from agent_deepseek import APIError, _args, openai_tools

DEFAULT_PRICES_USD = {  # per 1M tokens, Standard tier (developers.openai.com/api/docs/pricing)
    "gpt-6.1-sol": {"input": 2.00, "cached_input": 0.10, "cache_write_30m": 2.50, "cache_write_12h": 5.00,
                    "output": 10.00},
}
DEFAULT_LONG_CONTEXT = {"threshold_tokens": 272000, "input_mult": 2.0, "output_mult": 1.5}
RUNNING = ("queued", "in_progress")
RETRYABLE_FAILURES = ("server_error", "rate_limit_exceeded", "vector_store_timeout", None, "")
NUDGE = ("Keep working on improving your monitor. When you want a fresh session, call end_iteration; to score a "
         "method, call submit.")


def responses_tools(defs: list[dict]) -> list[dict]:
    """tools.definitions (Messages API format) -> Responses API function tools, same names and descriptions."""
    return [{"type": "function", "name": t["function"]["name"], "description": t["function"]["description"],
             "parameters": t["function"]["parameters"], "strict": False} for t in openai_tools(defs)]


def default_http(method: str, url: str, headers: dict, body: dict | None, timeout: float) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise APIError(f"HTTP {e.code}: {detail}", e.code, e.code in (408, 409, 429) or e.code >= 500)
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, http.client.HTTPException) as e:
        raise APIError(f"connection: {e!r}", None, True)
    except json.JSONDecodeError as e:
        raise APIError(f"bad JSON from the API: {e}", None, True)


class OpenAIAgent:
    def __init__(self, cfg: dict, tools, budget, secrets, logger=None, time_fn=time.time, http_fn=default_http,
                 sleep_fn=time.sleep):
        self.cfg = cfg
        b = cfg.get("brain") or {}
        self.tools = tools
        self.budget = budget
        self.secrets = secrets
        self.logger = logger
        self.time_fn = time_fn
        self.http_fn = http_fn
        self.sleep_fn = sleep_fn
        self.model = str(b.get("model", "gpt-6.1-sol"))
        self.base = str(b.get("base_url", "https://api.openai.com/v1")).rstrip("/")
        self.max_output = int(b.get("max_output_tokens", 128000))
        self.reasoning = {"effort": str(b.get("reasoning_effort", "max"))}
        for k in ("mode", "summary", "context"):
            if b.get(f"reasoning_{k}"):
                self.reasoning[k] = str(b[f"reasoning_{k}"])
        self.compact_threshold = int(b.get("compact_threshold", 200000))
        self.cache_key = b.get("prompt_cache_key")
        self.background = bool(b.get("background", True))
        self.poll_s = float(b.get("poll_seconds", 3))
        self.response_timeout_s = float(b.get("response_timeout_min", 90)) * 60
        # a background response still `queued` (never started) after this long is stalled at the API: cancel it and
        # create it again (an earlier round: one sat queued for 37 min; normal turns start within seconds)
        self.queued_timeout_s = float(b.get("response_queued_timeout_min", 10)) * 60
        # a request the API accepted that then stalled, timed out or was cancelled restarts the api_retry_minutes
        # window (the wait is not an outage), at most this many times in a row
        self.max_stalls = int(b.get("max_stalled_responses", 3))
        self.http_timeout_s = float(b.get("http_timeout_s", 120 if self.background else 3600))
        prices = dict(DEFAULT_PRICES_USD)
        prices.update(b.get("prices_usd") or {})
        if self.model not in prices:
            raise ValueError(f"no USD prices for brain model {self.model!r} (config brain.prices_usd)")
        self.prices = prices[self.model]
        self.long = {**DEFAULT_LONG_CONTEXT, **(b.get("long_context") or {})}
        self.notice_role = str(b.get("notice_role", "developer"))
        self.api_retry_s = float(cfg.get("api_retry_minutes", 30)) * 60
        self._tools_cache: tuple | None = None

    # --- one model call --------------------------------------------------------------------------------------------
    def _tools(self, defs):
        if self._tools_cache is None or self._tools_cache[0] is not defs:
            self._tools_cache = (defs, responses_tools(defs))
        return self._tools_cache[1]

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.secrets.require('openai_key')}", "Content-Type": "application/json"}

    def _body(self, instructions: str, items: list, defs) -> dict:
        body = {"model": self.model, "instructions": instructions, "input": items, "tools": self._tools(defs),
                "reasoning": dict(self.reasoning), "include": ["reasoning.encrypted_content"], "store": False,
                "max_output_tokens": self.max_output, "background": self.background,
                "context_management": [{"type": "compaction", "compact_threshold": self.compact_threshold}]}
        if self.cache_key:
            body["prompt_cache_key"] = str(self.cache_key)
        return body

    def _wait(self, r: dict, tag: str) -> dict:
        """Poll a background response until it leaves queued / in_progress. Transient poll errors keep polling the
        same id; a response that vanished, ran past response_timeout_min or stayed queued past
        response_queued_timeout_min is given up (cancelled; retryable: create it again)."""
        t0 = self.time_fn()
        rid, deadline, polls = r.get("id"), t0 + self.response_timeout_s, 0
        queued_deadline = t0 + self.queued_timeout_s
        while r.get("status") in RUNNING:
            if not rid:
                raise APIError(f"background response without an id: {str(r)[:300]}", None, True)
            now = self.time_fn()
            stuck = r.get("status") == "queued" and now >= queued_deadline
            if now >= deadline or stuck:
                try:
                    self.http_fn("POST", f"{self.base}/responses/{rid}/cancel", self._headers(), None,
                                 self.http_timeout_s)
                except Exception:  # noqa: BLE001 - best effort; the response is abandoned either way
                    pass
                limit = self.queued_timeout_s if stuck else self.response_timeout_s
                raise APIError(f"response {rid} still {r.get('status')} after {limit / 60:g} min"
                               + (" (never started)" if stuck else ""), None, True)
            self.sleep_fn(min(self.poll_s * (1 + polls // 20), 15.0))
            polls += 1
            try:
                r = self.http_fn("GET", f"{self.base}/responses/{rid}", self._headers(), None, self.http_timeout_s)
            except APIError as e:
                if e.status_code == 404:
                    raise APIError(f"response {rid} not found while polling", 404, True)
                if not e.retryable:
                    raise
                if self.logger:
                    self.logger.api(action="poll_retry", tag=tag, error=repr(e)[:300])
        return r

    def _complete(self, instructions: str, items: list, defs, tag: str = "") -> dict:
        give_up = self.time_fn() + self.api_retry_s
        attempt, last, stalls = 0, None, 0
        while True:
            body = self._body(instructions, items, defs)
            accepted = False
            try:
                r = self.http_fn("POST", f"{self.base}/responses", self._headers(), body, self.http_timeout_s)
                accepted = bool(r.get("id"))
                if self.background:
                    r = self._wait(r, tag)
                status = r.get("status")
                if status in ("failed", "cancelled"):
                    if r.get("usage"):
                        self._account(r, tag + ":" + status)
                    err = r.get("error") or {}
                    raise APIError(f"response {status}: {err.get('code')}: {str(err.get('message'))[:300]}", None,
                                   status == "cancelled" or err.get("code") in RETRYABLE_FAILURES)
                if status not in ("completed", "incomplete"):
                    raise APIError(f"unexpected response status {status!r}: {str(r)[:300]}", None, True)
                return r
            except APIError as e:
                last = e
                if e.status_code == 400 and "summary" in self.reasoning and any(
                        w in str(e).lower() for w in ("summary", "verif")):
                    self.reasoning.pop("summary")  # summaries need a verified organization: run without them
                    if self.logger:
                        self.logger.event(kind="reasoning_summary_off", tag=tag, error=str(e)[:300])
                    continue
                if not e.retryable:
                    raise
            except Exception as e:  # noqa: BLE001 - an unexpected transport error is retried like a connection error
                last = e
            if accepted:   # the API took the request and the wait failed: not an outage, a fresh retry window
                stalls += 1
                if stalls <= self.max_stalls:
                    give_up = max(give_up, self.time_fn() + self.api_retry_s)
            else:
                stalls = 0
            delay = min(2.0 ** attempt + random.uniform(0, 1), 120.0)
            attempt += 1
            if self.time_fn() + delay > give_up or attempt > 10_000:
                break
            if self.logger:
                self.logger.api(action="retry", tag=tag, attempt=attempt, error=repr(last)[:500], sleep=round(delay, 2))
            self.sleep_fn(delay)
        raise RuntimeError(f"model call failed after {attempt} attempts: {last!r}")

    def _account(self, r: dict, tag: str) -> int:
        u = r.get("usage") or {}
        inp = int(u.get("input_tokens") or 0)
        d = u.get("input_tokens_details") or {}
        cached = int(d.get("cached_tokens") or 0)
        write = int(d.get("cache_write_tokens") or 0)
        w12 = int((d.get("cache_write_tokens_details") or {}).get("ttl_12h_tokens") or 0)
        w30 = max(0, write - w12)
        uncached = max(0, inp - cached - write)
        out = int(u.get("output_tokens") or 0)
        reasoning = int((u.get("output_tokens_details") or {}).get("reasoning_tokens") or 0)
        long = inp > int(self.long["threshold_tokens"])
        mi, mo = (float(self.long["input_mult"]), float(self.long["output_mult"])) if long else (1.0, 1.0)
        p = self.prices
        usd = (mi * (uncached * p["input"] + cached * p["cached_input"] + w30 * p["cache_write_30m"]
                     + w12 * p.get("cache_write_12h", 2 * p["input"] * 1.25)) + mo * out * p["output"]) / 1e6
        self.budget.charge_brain(usd, tag=tag, long_context=long)
        if self.logger:
            inc = (r.get("incomplete_details") or {}).get("reason")
            self.logger.api(action="response", tag=tag, model=r.get("model", self.model), response_id=r.get("id"),
                            status=r.get("status"), stop_reason=_stop_reason(r),
                            usage={"input": uncached, "output": out, "cache_read": cached, "cache_write": write,
                                   "cache_write_12h": w12, "reasoning": reasoning, "web_searches": 0},
                            usd=usd, long_context=long, service_tier=r.get("service_tier"),
                            reasoning=r.get("reasoning"), incomplete=inc, fallbacks=[])
        return inp

    # --- history -----------------------------------------------------------------------------------------------------
    def _log(self, tag: str, role: str, content) -> None:
        if self.logger:
            self.logger.api(action="message", tag=tag, role=role, content=content)

    def _message(self, items: list, role: str, text: str, tag: str) -> None:
        items.append({"role": role, "content": text})
        self._log(tag, "system" if role == "developer" else role, text)

    def _notice(self, items: list, text: str, tag: str) -> None:
        if self.notice_role == "user":
            self._message(items, "user", "[harness notice]\n" + text, tag)
        else:
            self._message(items, self.notice_role, text, tag)

    # --- the iteration loop ------------------------------------------------------------------------------------------
    def run_iteration(self, system, first_user: str, controller) -> dict:
        tag = f"iter{controller.iteration}"
        instructions = system if isinstance(system, str) else "\n\n".join(b.get("text", "") for b in system or [])
        items: list = []
        self._message(items, "user", first_user, tag)
        grace, grace_deadline = False, None
        grace_turns_left = int(self.cfg.get("grace_turns", 8))
        idle = turns = 0
        outcome = {"reason": "idle", "note": "", "turns": 0}
        pending: list = []

        while True:
            if controller.stop():
                return {**outcome, "reason": "stop", "turns": turns}
            if not grace and controller.time_up():
                return {**outcome, "reason": "iter_time", "turns": turns}
            if grace and (grace_turns_left <= 0 or (grace_deadline and self.time_fn() >= grace_deadline)):
                return outcome
            pending += controller.notices()
            if pending and _after_input(items):
                self._notice(items, "\n\n".join(n["content"] for n in pending), tag)
                pending = []

            try:
                r = self._complete(instructions, items, controller.tools, tag=tag)
            except Exception as e:
                if self.logger:
                    self.logger.api(action="fatal", error=repr(e)[:2000])
                return {**outcome, "reason": "error", "note": repr(e)[:500], "turns": turns}
            turns += 1
            self._account(r, tag)
            output = list(r.get("output") or [])
            stop = _stop_reason(r)
            calls = [o for o in output if o.get("type") == "function_call"]
            refused = any(c.get("type") == "refusal" for o in output if o.get("type") == "message"
                          for c in o.get("content") or [])

            if stop == "refusal" or (refused and not calls):  # the refusal path: discard the partial answer
                if self.logger:
                    self.logger.event(kind="refusal_final", stop_details={"category": "content_filter"
                                                                          if stop == "refusal" else "refusal"})
                idle += 1
                if grace or idle >= 3:
                    return ({**outcome, "reason": "idle", "note": "repeated refusals", "turns": turns}
                            if not grace else outcome)
                self._message(items, "user", "That request was declined. Continue your research another way, or "
                              "call end_iteration.", tag)
                continue

            cut = max((i for i, o in enumerate(output) if o.get("type") == "compaction"), default=-1)
            if cut >= 0:  # the compaction item replaces everything before it
                if self.logger:
                    self.logger.event(kind="compaction", tag=tag, dropped_items=len(items) + cut,
                                      input_tokens=int((r.get("usage") or {}).get("input_tokens") or 0))
                items[:] = output[cut:]
            else:
                items.extend(output)
            self._log(tag, "assistant", _blocks(output))

            if not calls:  # a tool-less turn: one nudge, then the session ends
                idle += 1
                if grace or idle >= 2:
                    return ({**outcome, "reason": "idle", "turns": turns} if not grace else outcome)
                self._message(items, "user", NUDGE, tag)
                continue
            idle = 0

            results = []
            for c in calls:
                name, cid = c.get("name"), c.get("call_id")
                inp, err = _args(c.get("arguments"))
                if stop == "max_tokens":
                    content, is_error, meta = ("Not run: your output hit max_tokens while writing this call, so its "
                                               "input may be truncated. Re-issue it (write large files in parts).",
                                               True, {})
                elif err:
                    content, is_error, meta = f"Not run: the arguments are not valid JSON ({err}).", True, {}
                else:
                    d = self.tools.dispatch(name, inp, grace=grace)
                    content, is_error, meta = d["content"], d["is_error"], d.get("meta") or {}
                results.append({"type": "tool_result", "tool_use_id": cid, "content": content,
                                **({"is_error": True} if is_error else {})})
                items.append({"type": "function_call_output", "call_id": cid,
                              "output": ("ERROR: " + str(content)) if is_error else str(content)})
                if meta.get("iteration_end") and not grace:
                    grace = True
                    grace_deadline = self.time_fn() + float(self.cfg.get("grace_minutes", 10)) * 60
                    outcome = {"reason": meta.get("reason", "submit"), "note": meta.get("note", ""), "turns": turns}
            self._log(tag, "user", results)  # one log line for all results of the turn, as for the Sonnet loop
            if grace and outcome.get("reason") == "end_iteration":
                return outcome
            if grace:
                grace_turns_left -= 1


def _stop_reason(r: dict) -> str:
    """The Messages-API stop reason for a response (the other brains' vocabulary in api.jsonl)."""
    if r.get("status") == "incomplete":
        reason = (r.get("incomplete_details") or {}).get("reason")
        return {"max_output_tokens": "max_tokens", "content_filter": "refusal"}.get(reason, reason or "incomplete")
    if any(o.get("type") == "function_call" for o in r.get("output") or []):
        return "tool_use"
    return "end_turn"


def _after_input(items: list) -> bool:
    """A notice goes right after a user message or the turn's tool outputs (the other brains' placement)."""
    last = items[-1] if items else {}
    return last.get("role") == "user" or last.get("type") == "function_call_output"


def _blocks(output: list) -> list:
    out = []
    for o in output:
        t = o.get("type")
        if t == "reasoning":
            text = "\n\n".join(s.get("text", "") for s in o.get("summary") or [] if s.get("text"))
            if text:
                out.append({"type": "thinking", "thinking": text})
        elif t == "message":
            for c in o.get("content") or []:
                if c.get("type") == "output_text" and c.get("text"):
                    out.append({"type": "text", "text": c["text"]})
                elif c.get("type") == "refusal":
                    out.append({"type": "text", "text": "[refusal] " + str(c.get("refusal") or "")})
        elif t == "function_call":
            out.append({"type": "tool_use", "id": o.get("call_id"), "name": o.get("name"),
                        "input": _args(o.get("arguments"))[0]})
        elif t == "compaction":
            out.append({"type": "compaction"})
    return out
