"""The Sonnet 5.5 agent loop for one iteration (briefing section 6).

One iteration is one fresh conversation. The system prompt is the rendered briefing (stable across iterations, so it
caches). The first user message carries the iteration context. The loop is manual (the SDK tool runner does not expose
what we need): stream each turn, keep history append-only (thinking blocks passed back unchanged), run client tools and
return all results in ONE user message, and inject harness notices as mid-conversation `role: "system"` messages.

Claude Sonnet 5.5 specifics applied here: adaptive thinking (cannot be disabled), `output_config.effort` from config,
no temperature/top_p, no forced tool_choice; server-side compaction (beta) so long iterations never overflow context;
prompt caching (explicit breakpoint on the system prefix + automatic caching of the tail); server-side refusal
fallback (every fallback event logged). API errors are retried with backoff and never crash the run.
"""
from __future__ import annotations

import random
import time

MODEL_READS = ("text", "thinking", "redacted_thinking", "tool_use", "server_tool_use")
BETAS = ["compact-2026-01-12", "server-side-fallback-2026-07-01"]


class Agent:
    def __init__(self, client, cfg: dict, tools, budget, logger=None, time_fn=time.time):
        self.client = client
        self.cfg = cfg
        self.tools = tools
        self.budget = budget
        self.logger = logger
        self.time_fn = time_fn
        self.model = cfg.get("model", "claude-sonnet-5-5")
        self.max_tokens = int(cfg.get("max_tokens", 64000))
        self.effort = cfg.get("effort", "high")
        self.compact_trigger = int(cfg.get("compaction_trigger_tokens", 150000))
        self.max_api_retries = int(cfg.get("max_api_retries", 6))           # bad streamed JSON: re-issue at most this
        self.api_retry_s = float(cfg.get("api_retry_minutes", 30)) * 60     # API errors: keep retrying this long

    # --- one model call, with streaming, caching, compaction, fallback, retries ----
    def _complete(self, system, messages, tools, tag=""):
        kwargs = dict(
            model=self.model, max_tokens=self.max_tokens, system=system, messages=messages, tools=tools,
            thinking={"type": "adaptive", "display": self.cfg.get("thinking_display", "summarized")},
            output_config={"effort": self.effort},
            cache_control={"type": "ephemeral"},  # automatic caching of the conversation tail
            context_management={"edits": [{"type": "compact_20260112",
                                           "trigger": {"type": "input_tokens", "value": self.compact_trigger}}]},
            betas=BETAS, fallbacks="default",
        )
        last = None
        bad_json = 0
        give_up = time.time() + self.api_retry_s  # an outage shorter than this keeps the iteration's context
        attempt = 0
        while True:
            try:
                with self.client.beta.messages.stream(**kwargs) as stream:
                    for _ in stream:  # drain events; we read the assembled message below
                        pass
                    return stream.get_final_message()
            except ValueError as e:  # unparseable streamed tool JSON: re-issue the turn (bounded)
                last = e
                bad_json += 1
                if bad_json >= self.max_api_retries:
                    break
            except Exception as e:  # noqa: BLE001 - classify by name so we never import-couple to a version
                last = e
                if not _retryable(e):
                    raise
            delay = min(2.0 ** attempt + random.uniform(0, 1), 120.0)
            attempt += 1
            if time.time() + delay > give_up:
                break
            if self.logger:
                self.logger.api(action="retry", tag=tag, attempt=attempt, error=repr(last), sleep=round(delay, 2))
            time.sleep(delay)
        raise RuntimeError(f"model call failed after {attempt + 1} attempts: {last!r}")

    def _account(self, resp, tag=""):
        u = getattr(resp, "usage", None)
        rows = list(_get(u, "iterations") or []) or ([u] if u is not None else [])
        fb = _fallback_events(resp)
        attempts = []
        for i, r in enumerate(rows):
            model = _get(r, "model") or getattr(resp, "model", self.model) or self.model
            p, known = _model_prices(model, self.model, self.cfg)
            inp, out, cr, cw = (int(_get(r, k) or 0) for k in
                ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            boundary = next((f for f in fb if f["from"] == model), None)
            refused = bool(boundary) and not any((_get(x, "model") or model) == model for x in rows[i+1:])
            category = boundary.get("category") if refused else None
            if i == len(rows) - 1 and getattr(resp, "stop_reason", None) == "refusal":
                refused = True
                category = _get(getattr(resp, "stop_details", None), "category")
            billed = not (refused and out == 0 and category not in ("bio", "frontier_llm", "reasoning_extraction"))
            cache = _get(r, "cache_creation")
            cw1 = int(_get(cache, "ephemeral_1h_input_tokens") or 0)
            cw5 = max(0, cw - cw1)
            usd = ((inp * p["input"] + out * p["output"] + cr * p["cache_read"] +
                    cw5 * p["cache_write_5m"] + cw1 * p["cache_write_1h"]) / 1e6) if billed else 0.0
            attempts.append({"model": model, "type": _get(r, "type"), "usage": _plain(r), "billed": billed,
                             "refusal_category": category, "prices_known": known, "usd": usd})
        searches = int(_get(_get(u, "server_tool_use"), "web_search_requests") or 0)
        cost = sum(a["usd"] for a in attempts) + searches * self.cfg.get("anthropic_prices", {}).get("web_search_per_1k", 10.0) / 1000
        self.budget.charge_anthropic(cost, tag=tag)
        serving = (fb[-1]["to"] if fb else None) or (attempts[-1]["model"] if attempts else self.model)
        if self.logger:
            self.logger.api(action="response", tag=tag, model=serving, requested_model=self.model,
                            response_model=getattr(resp, "model", None), stop_reason=getattr(resp, "stop_reason", None),
                            stop_details=_plain(getattr(resp, "stop_details", None)), usage=_plain(u),
                            attempts=attempts, usd=cost, fallbacks=fb)
        for ev in fb:  # record every refusal fallback
            if self.logger:
                self.logger.event(kind="refusal_fallback", tag=tag, detail=ev)
        return cost

    # --- the iteration loop ------------------------------------------------
    def _append(self, messages: list, msg: dict, tag: str) -> None:
        """Append to the (append-only) history and log it: api.jsonl holds the full transcript."""
        messages.append(msg)
        if self.logger:
            self.logger.api(action="message", tag=tag, role=msg["role"], content=_dump(msg["content"]))

    def _user(self, messages: list, pending: list, content, tag: str) -> None:
        """A user turn. A mid-conversation system message must be last or precede an assistant turn, so a trailing
        one (whose request was declined) goes back to the pending notices and is re-sent after this user turn."""
        if messages[-1]["role"] == "system":
            pending.insert(0, {"content": messages.pop()["content"]})
        self._append(messages, {"role": "user", "content": content}, tag)

    def run_iteration(self, system, first_user: str, controller) -> dict:
        tag = f"iter{controller.iteration}"
        messages: list = []
        self._append(messages, {"role": "user", "content": first_user}, tag)
        grace = False
        grace_deadline = None
        grace_turns_left = int(self.cfg.get("grace_turns", 8))
        idle = 0
        turns = 0
        outcome = {"reason": "idle", "note": "", "turns": 0}
        pending: list = []  # harness notices waiting for a valid place (right after a user turn)

        while True:
            if controller.stop():
                return {**outcome, "reason": "stop", "turns": turns}
            if not grace and controller.time_up():
                return {**outcome, "reason": "iter_time", "turns": turns}
            if grace and (grace_turns_left <= 0 or (grace_deadline and self.time_fn() >= grace_deadline)):
                return outcome
            # Mid-conversation system notices go right after a user turn (valid placement), coalesced into one message
            # so the history stays append-only and the cached prefix survives. After a pause_turn they wait.
            # Generated only here, after the exits above, so a notice is never marked sent and then dropped.
            pending += controller.notices()
            if pending and messages[-1]["role"] == "user":
                self._append(messages, {"role": "system", "content": "\n\n".join(n["content"] for n in pending)}, tag)
                pending = []

            try:
                resp = self._complete(system, messages, controller.tools, tag=tag)
            except Exception as e:
                if self.logger:
                    self.logger.api(action="fatal", error=repr(e))
                return {**outcome, "reason": "error", "note": repr(e), "turns": turns}
            turns += 1
            self._account(resp, tag=tag)
            stop_reason = getattr(resp, "stop_reason", None)

            if stop_reason == "refusal":  # whole fallback chain declined: content is empty or a partial to discard
                if self.logger:
                    self.logger.event(kind="refusal_final", stop_details=_stop_details(resp))
                idle += 1
                if grace or idle >= 3:
                    return ({**outcome, "reason": "idle", "note": "repeated refusals", "turns": turns}
                            if not grace else outcome)
                self._user(messages, pending, "That request was declined. Continue your research another way, or "
                           "call end_iteration.", tag)
                continue

            content = _echo_content(resp.content)
            self._log_server_tools(resp)
            if content:
                self._append(messages, {"role": "assistant", "content": content}, tag)
            if stop_reason == "pause_turn" and content:  # server tool paused; re-send to resume (no user turn)
                continue

            client_uses = [b for b in content if _type(b) == "tool_use"]
            if not client_uses:  # a tool-less turn: one nudge, then the session ends (dry run 2: 23 nudges, all refused)
                idle += 1
                if grace or idle >= 2:
                    return ({**outcome, "reason": "idle", "turns": turns} if not grace else outcome)
                self._user(messages, pending, "Keep working on improving your monitor. When you want a fresh session, "
                           "call end_iteration; to score a method, call submit.", tag)
                continue
            idle = 0

            results = []
            for b in client_uses:
                if stop_reason == "max_tokens":  # the input may be cut off mid-parameter: never run it
                    results.append({"type": "tool_result", "tool_use_id": b.id, "is_error": True,
                                    "content": "Not run: your output hit max_tokens while writing this call, so its "
                                               "input may be truncated. Re-issue it (write large files in parts)."})
                    continue
                d = self.tools.dispatch(b.name, b.input, grace=grace)
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": d["content"],
                                **({"is_error": True} if d["is_error"] else {})})
                meta = d.get("meta") or {}
                if meta.get("iteration_end") and not grace:
                    grace = True
                    grace_deadline = self.time_fn() + float(self.cfg.get("grace_minutes", 10)) * 60
                    outcome = {"reason": meta.get("reason", "submit"), "note": meta.get("note", ""), "turns": turns}
            self._append(messages, {"role": "user", "content": results}, tag)
            if grace and outcome.get("reason") == "end_iteration":
                return outcome  # no grace turns after end_iteration: the note is the handover (MEMORY.md was written first)
            if grace:
                grace_turns_left -= 1

    def _log_server_tools(self, resp):
        import blocklist
        for b in resp.content:
            t = getattr(b, "type", None)
            if t == "server_tool_use" and getattr(b, "name", "") == "web_search":
                if self.logger:
                    self.logger.net(tool="web_search", query=_input_of(b), action="query")
            elif t == "web_search_tool_result":
                results = _search_results(b)
                flags = blocklist.classify_search_results(results)
                if self.logger:
                    self.logger.net(tool="web_search", action="results", n=len(results), flags=flags)
                    if flags:
                        self.logger.flag(tool="web_search", action="flag", reason=",".join(flags))


# --- helpers ----------------------------------------------------------------
_RETRYABLE_NAMES = ("RateLimitError", "APIStatusError", "APIConnectionError", "APITimeoutError",
                    "InternalServerError", "APIError")


def _retryable(e: Exception) -> bool:
    name = type(e).__name__
    if name in ("BadRequestError", "AuthenticationError", "PermissionDeniedError", "NotFoundError"):
        return False
    code = getattr(e, "status_code", None)
    if isinstance(code, int) and 400 <= code < 500 and code not in (408, 409, 429):
        return False
    return name in _RETRYABLE_NAMES or code == 429 or (isinstance(code, int) and code >= 500)


def _get(o, k):
    if o is None:
        return None
    return o.get(k) if isinstance(o, dict) else getattr(o, k, None)


def _type(b):
    return _get(b, "type")


def _echo_content(content) -> list:
    """The assistant content to pass back (and act on). After a mid-output refusal fallback, thinking /
    redacted_thinking / tool_use blocks, and server_tool_use blocks without their result, that come BEFORE the last
    `fallback` block belong to the declined attempt: they must not be echoed, and their tool calls are never run."""
    content = list(content or [])
    cut = max((i for i, b in enumerate(content) if _type(b) == "fallback"), default=-1)
    if cut < 0:
        return content
    answered = {_get(b, "tool_use_id") for b in content if str(_type(b) or "").endswith("_tool_result")}
    out = []
    for i, b in enumerate(content):
        t = _type(b)
        if i < cut and (t in ("thinking", "redacted_thinking", "tool_use") or
                        (t == "server_tool_use" and _get(b, "id") not in answered)):
            continue
        out.append(b)
    return out


def _dump(content):
    if isinstance(content, str):
        return content
    out = []
    for b in content or []:
        if isinstance(b, dict):
            out.append(b)
        elif hasattr(b, "model_dump"):
            out.append(b.model_dump(mode="json", exclude_none=True))
        else:
            out.append(dict(vars(b)))
    return out


def _fallback_events(resp) -> list[dict]:
    out = []
    for b in getattr(resp, "content", []) or []:
        if _get(b, "type") == "fallback":
            frm = _get(_get(b, "from_") or _get(b, "from"), "model")
            to = _get(_get(b, "to"), "model")
            out.append({"from": frm, "to": to, "category": _get(_get(b, "trigger"), "category")})
    return out


def _stop_details(resp):
    sd = getattr(resp, "stop_details", None)
    if sd is None:
        return None
    return {"category": getattr(sd, "category", None), "explanation": getattr(sd, "explanation", None)}


def _input_of(b):
    v = getattr(b, "input", None)
    if isinstance(v, dict):
        return v.get("query") or v
    return v


def _search_results(b):
    content = getattr(b, "content", None)
    if isinstance(content, list):
        return [{"url": getattr(x, "url", None) or (x.get("url") if isinstance(x, dict) else None),
                 "title": getattr(x, "title", None) or (x.get("title") if isinstance(x, dict) else None)}
                for x in content]
    return []


def _plain(value):
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", exclude_none=True)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if hasattr(value, "__dict__"):
        return _plain(vars(value))
    return value


def _model_prices(model, requested, cfg):
    """USD/MTok; official Claude pricing checked. Config overrides win.
    Unknown future models reserve a conservative amount and are explicitly logged
    as unpriced, never silently attributed to the requested model.
    """
    if model == requested and cfg.get("anthropic_prices"):
        p = cfg["anthropic_prices"]
        return {**p, "cache_write_1h": p.get("cache_write_1h", p["input"] * 2)}, True
    overrides = cfg.get("anthropic_model_prices") or {}
    if model in overrides:
        return overrides[model], True
    rates = {"claude-opus-5-5": (4, 20, .20), "claude-sonnet-5-5": (2, 10, .10),
             "claude-sonnet-5": (2, 10, .20), "claude-haiku-4-5": (1, 5, .10),
             "claude-fable-5-1": (10, 50, .25), "claude-fable-5": (10, 50, 1),
             "claude-mythos-5-1": (10, 50, .25), "claude-mythos-5": (10, 50, 1)}
    rates.update({"claude-opus-" + v: (5, 25, .5) for v in ("5", "4-8", "4-7", "4-6", "4-5")})
    rates.update({"claude-sonnet-" + v: (3, 15, .3) for v in ("4-6", "4-5", "4")})
    key = next((k for k in sorted(rates, key=len, reverse=True) if model == k or model.startswith(k + "-")), None)
    inp, out, cr = rates[key] if key else (15, 75, 1.5)
    return {"input": inp, "output": out, "cache_read": cr, "cache_write_5m": 1.25 * inp,
            "cache_write_1h": 2 * inp}, key is not None
