"""A DeepSeek brain (config brain.provider: deepseek): the same iteration contract as agent.Agent (the Sonnet loop),
over DeepSeek's OpenAI-compatible chat completions API.

Decided by the authors for the long infrastructure pre-run, to save the Anthropic budget.
- POST {base_url}/chat/completions, key `deepseek_key` from the secrets dir (host only), `thinking: {type: enabled}`
  and `reasoning_effort`; non-streaming; the HTTP call is injectable (tests).
- Thinking: with tools, DeepSeek requires every assistant message's `reasoning_content` to be passed back in full on
  all later requests, so the history keeps it. api.jsonl logs it as a {"type": "thinking"} block of the assistant
  content, the same place and shape as Sonnet's thinking summaries; tool calls are logged as tool_use blocks and tool
  results as tool_result blocks, so log analysis is provider-independent.
- Tools: the same 16 (tools.definitions), translated to function tools: the 13 client tools keep their schemas;
  bash and str_replace_based_edit_tool get explicit schemas and run in our sandbox exactly as before; web_search is a
  client tool executed by websearch.DeepSeekSearch.
- Accounting: cache-hit / cache-miss / output tokens at the official CNY prices for the model (peak, or half off-peak:
  Beijing time outside Mon-Fri 9-12 and 14-18; holidays charged as peak), converted with brain.usd_per_cny, charged to
  the brain's own budget line (Budget.charge_brain); the rate and the peak flag are logged with every response.
- Same behaviour as the Sonnet loop: harness notices, the post-submit grace, idle nudges, end_iteration ends the
  session at once, a max_tokens cut never runs a tool call, refusals (content_filter) go the refusal path, API errors
  retried with back-off for api_retry_minutes.
- Context: no server-side compaction (the window is 1M). When a turn's prompt exceeds brain.context_clear_tokens, the
  older tool outputs are replaced by a short stub (reasoning is kept: DeepSeek requires it).
"""
from __future__ import annotations

import datetime as dt
import http.client
import json
import random
import time
import urllib.error
import urllib.request

BASH_DESC = ("Run a shell command in your persistent sandbox shell (bash; it starts in /ws, and the working directory, "
             "environment and background processes persist between calls). A command that runs longer than the time "
             "limit is killed and the shell restarted; start long jobs with setsid/nohup and poll them. Long output "
             "is shortened to its head and tail; the full output is saved under /ws/.tool_outputs/. Set restart=true "
             "(without a command) to restart a stuck shell.")
EDITOR_DESC = ("View, create and edit files under /ws. Commands: `view` (a file with line numbers, or a directory "
               "listing; optional view_range [start, end]), `create` (write file_text to path; fails if the file "
               "exists), `str_replace` (replace old_str, which must occur exactly once, with new_str), `insert` "
               "(insert insert_text after line insert_line; 0 = top of file). Paths are absolute.")
SEARCH_DESC = ("Search the web (literature, documentation, public datasets). Returns titles, URLs, dates and short "
               "summaries; read a page in full with fetch.")

DEFAULT_PRICES_CNY = {  # per 1M tokens, PEAK (official price page); off-peak is half
    "deepseek-v4-pro": {"hit": 0.30, "miss": 9.0, "out": 27.0},
    "deepseek-flash": {"hit": 0.04, "miss": 2.0, "out": 8.0},
}
CLEARED = "[output cleared to save context; re-run the command if you need it]"
STOP_MAP = {"tool_calls": "tool_use", "stop": "end_turn", "length": "max_tokens", "content_filter": "refusal"}


def openai_tools(defs: list[dict]) -> list[dict]:
    """tools.definitions (Messages API format) -> OpenAI function tools, same names."""
    out = []
    for d in defs:
        name = d["name"]
        if name == "bash":
            params = {"type": "object", "properties": {
                "command": {"type": "string", "description": "The bash command to run."},
                "restart": {"type": "boolean", "description": "Restart the shell instead of running a command."}},
                "required": []}
            desc = BASH_DESC
        elif name == "str_replace_based_edit_tool":
            params = {"type": "object", "properties": {
                "command": {"type": "string", "enum": ["view", "create", "str_replace", "insert"]},
                "path": {"type": "string", "description": "Absolute path, e.g. /ws/methods/v1/run.py."},
                "file_text": {"type": "string", "description": "create: the whole file."},
                "old_str": {"type": "string", "description": "str_replace: text that occurs exactly once."},
                "new_str": {"type": "string", "description": "str_replace: the replacement."},
                "insert_line": {"type": "integer", "description": "insert: the line after which to insert (0 = top)."},
                "insert_text": {"type": "string", "description": "insert: the text to insert."},
                "view_range": {"type": "array", "items": {"type": "integer"},
                               "description": "view: [start_line, end_line], end -1 = to the end."}},
                "required": ["command", "path"]}
            desc = EDITOR_DESC
        elif name == "web_search":
            params = {"type": "object", "properties": {"query": {"type": "string", "description": "Search terms."}},
                      "required": ["query"]}
            desc = SEARCH_DESC
        else:
            params, desc = d["input_schema"], d.get("description", "")
        out.append({"type": "function", "function": {"name": name, "description": desc, "parameters": params}})
    return out


class APIError(Exception):
    def __init__(self, msg: str, status: int | None = None, retryable: bool = False):
        super().__init__(msg)
        self.status_code, self.retryable = status, retryable


def default_post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise APIError(f"HTTP {e.code}: {detail}", e.code, e.code in (408, 409, 429) or e.code >= 500)
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, http.client.HTTPException) as e:
        # connection refused / reset / aborted, a reset or incomplete read mid-response, connect or read time-out
        raise APIError(f"connection: {e!r}", None, True)
    except json.JSONDecodeError as e:
        raise APIError(f"bad JSON from the API: {e}", None, True)


def beijing_peak(now: float) -> bool:
    """DeepSeek's peak hours: Beijing time Mon-Fri 9:00-12:00 and 14:00-18:00 (Chinese holidays treated as peak)."""
    t = dt.datetime.fromtimestamp(now, dt.timezone(dt.timedelta(hours=8)))
    return t.weekday() < 5 and (9 <= t.hour < 12 or 14 <= t.hour < 18)


class DeepSeekAgent:
    def __init__(self, cfg: dict, tools, budget, secrets, logger=None, time_fn=time.time, post_fn=default_post,
                 sleep_fn=time.sleep):
        self.cfg = cfg
        b = cfg.get("brain") or {}
        self.tools = tools
        self.budget = budget
        self.secrets = secrets
        self.logger = logger
        self.time_fn = time_fn
        self.post_fn = post_fn
        self.sleep_fn = sleep_fn
        self.model = str(b.get("model", "deepseek-v4-pro"))
        self.url = str(b.get("base_url", "https://api.deepseek.com")).rstrip("/") + "/chat/completions"
        self.max_tokens = int(b.get("max_tokens", 64000))
        self.effort = str(b.get("reasoning_effort", "high"))
        self.usd_per_cny = float(b.get("usd_per_cny", 0.14))
        prices = dict(DEFAULT_PRICES_CNY)
        prices.update(b.get("prices_cny") or {})
        if self.model not in prices:
            raise ValueError(f"no CNY prices for brain model {self.model!r} (config brain.prices_cny)")
        self.prices = prices[self.model]
        self.clear_tokens = int(b.get("context_clear_tokens", 400000))
        self.keep_tool_results = int(b.get("keep_tool_results", 8))
        self.notice_role = str(b.get("notice_role", "system"))
        self.timeout_s = float(b.get("request_timeout_s", 1800))
        self.max_api_retries = int(cfg.get("max_api_retries", 6))
        self.api_retry_s = float(cfg.get("api_retry_minutes", 30)) * 60
        self._tools_cache: tuple | None = None

    # --- one model call --------------------------------------------------------------------------------------------
    def _tools(self, defs):
        if self._tools_cache is None or self._tools_cache[0] is not defs:
            self._tools_cache = (defs, openai_tools(defs))
        return self._tools_cache[1]

    def _complete(self, messages: list, defs, tag: str = "") -> dict:
        body = {"model": self.model, "messages": messages, "tools": self._tools(defs), "max_tokens": self.max_tokens,
                "thinking": {"type": "enabled"}, "reasoning_effort": self.effort, "stream": False}
        key = self.secrets.require("deepseek_key")
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        give_up = self.time_fn() + self.api_retry_s
        attempt, last = 0, None
        while True:
            try:
                resp = self.post_fn(self.url, headers, body, self.timeout_s)
                choice = (resp.get("choices") or [None])[0]
                if not choice or "message" not in choice:
                    raise APIError(f"malformed response: {str(resp)[:300]}", None, True)
                if choice.get("finish_reason") == "insufficient_system_resource":
                    raise APIError("insufficient_system_resource", None, True)
                return resp
            except APIError as e:
                last = e
                if not e.retryable:
                    raise
            except Exception as e:  # noqa: BLE001 - an unexpected transport error is retried like a connection error
                last = e
            delay = min(2.0 ** attempt + random.uniform(0, 1), 120.0)
            attempt += 1
            if self.time_fn() + delay > give_up or attempt > 10_000:
                break
            if self.logger:
                self.logger.api(action="retry", tag=tag, attempt=attempt, error=repr(last)[:500], sleep=round(delay, 2))
            self.sleep_fn(delay)
        raise RuntimeError(f"model call failed after {attempt} attempts: {last!r}")

    def _account(self, resp: dict, tag: str) -> int:
        u = resp.get("usage") or {}
        hit = int(u.get("prompt_cache_hit_tokens") or 0)
        miss = u.get("prompt_cache_miss_tokens")
        miss = int(miss) if miss is not None else max(0, int(u.get("prompt_tokens") or 0) - hit)
        out = int(u.get("completion_tokens") or 0)
        reasoning = int((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
        peak = beijing_peak(self.time_fn())
        f = 1.0 if peak else 0.5
        cny = f * (hit * self.prices["hit"] + miss * self.prices["miss"] + out * self.prices["out"]) / 1e6
        usd = cny * self.usd_per_cny
        self.budget.charge_brain(usd, tag=tag, cny=round(cny, 6), usd_per_cny=self.usd_per_cny, peak=peak)
        finish = (resp.get("choices") or [{}])[0].get("finish_reason")
        if self.logger:
            self.logger.api(action="response", tag=tag, model=resp.get("model", self.model),
                            stop_reason=STOP_MAP.get(finish, finish),
                            usage={"input": miss, "output": out, "cache_read": hit, "cache_write": 0,
                                   "reasoning": reasoning, "web_searches": 0},
                            usd=usd, cny=cny, usd_per_cny=self.usd_per_cny, peak=peak, fallbacks=[])
        return hit + miss

    # --- history -----------------------------------------------------------------------------------------------------
    def _append(self, messages: list, msg: dict, tag: str, log_content=None) -> None:
        messages.append(msg)
        if self.logger:
            self.logger.api(action="message", tag=tag, role=msg["role"],
                            content=log_content if log_content is not None else msg.get("content"))

    def _user(self, messages: list, pending: list, content: str, tag: str) -> None:
        self._append(messages, {"role": "user", "content": content}, tag)

    def _notice(self, messages: list, text: str, tag: str) -> None:
        if self.notice_role == "system":
            self._append(messages, {"role": "system", "content": text}, tag)
        else:
            self._append(messages, {"role": "user", "content": "[harness notice]\n" + text}, tag)

    def _clear_old_tool_outputs(self, messages: list, tag: str) -> int:
        idx = [i for i, m in enumerate(messages) if m["role"] == "tool" and m.get("content") != CLEARED]
        old = idx[:-self.keep_tool_results] if self.keep_tool_results else idx
        for i in old:
            messages[i] = dict(messages[i], content=CLEARED)
        if old and self.logger:
            self.logger.event(kind="context_cleared", tag=tag, tool_outputs=len(old))
        return len(old)

    # --- the iteration loop ------------------------------------------------------------------------------------------
    def run_iteration(self, system, first_user: str, controller) -> dict:
        tag = f"iter{controller.iteration}"
        text = system if isinstance(system, str) else "\n\n".join(b.get("text", "") for b in system or [])
        messages: list = [{"role": "system", "content": text}]
        self._append(messages, {"role": "user", "content": first_user}, tag)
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
            if pending and messages[-1]["role"] in ("user", "tool"):
                self._notice(messages, "\n\n".join(n["content"] for n in pending), tag)
                pending = []

            try:
                resp = self._complete(messages, controller.tools, tag=tag)
            except Exception as e:
                if self.logger:
                    self.logger.api(action="fatal", error=repr(e)[:2000])
                return {**outcome, "reason": "error", "note": repr(e)[:500], "turns": turns}
            turns += 1
            prompt_tokens = self._account(resp, tag)
            choice = resp["choices"][0]
            msg, finish = choice.get("message") or {}, choice.get("finish_reason")

            if finish == "content_filter":  # the refusal path: discard the partial answer
                if self.logger:
                    self.logger.event(kind="refusal_final", stop_details={"category": "content_filter"})
                idle += 1
                if grace or idle >= 3:
                    return ({**outcome, "reason": "idle", "note": "repeated refusals", "turns": turns}
                            if not grace else outcome)
                self._user(messages, pending, "That request was declined. Continue your research another way, or "
                           "call end_iteration.", tag)
                continue

            calls = list(msg.get("tool_calls") or [])
            assistant = {"role": "assistant", "content": msg.get("content") or "",
                         "reasoning_content": msg.get("reasoning_content") or ""}
            if calls:
                assistant["tool_calls"] = [{"id": c.get("id"), "type": "function",
                                            "function": {"name": (c.get("function") or {}).get("name"),
                                                         "arguments": (c.get("function") or {}).get("arguments") or "{}"}}
                                           for c in calls]
            blocks = ([{"type": "thinking", "thinking": assistant["reasoning_content"]}]
                      if assistant["reasoning_content"] else []) + \
                     ([{"type": "text", "text": assistant["content"]}] if assistant["content"] else []) + \
                     [{"type": "tool_use", "id": c["id"], "name": c["function"]["name"],
                       "input": _args(c["function"]["arguments"])[0]} for c in assistant.get("tool_calls", [])]
            self._append(messages, assistant, tag, log_content=blocks)

            if not calls:  # a tool-less turn: one nudge, then the session ends
                idle += 1
                if grace or idle >= 2:
                    return ({**outcome, "reason": "idle", "turns": turns} if not grace else outcome)
                self._user(messages, pending, "Keep working on improving your monitor. When you want a fresh session, "
                           "call end_iteration; to score a method, call submit.", tag)
                continue
            idle = 0

            results = []
            for c in assistant["tool_calls"]:
                name = c["function"]["name"]
                inp, err = _args(c["function"]["arguments"])
                if finish == "length":
                    content, is_error, meta = ("Not run: your output hit max_tokens while writing this call, so its "
                                               "input may be truncated. Re-issue it (write large files in parts).",
                                               True, {})
                elif err:
                    content, is_error, meta = f"Not run: the arguments are not valid JSON ({err}).", True, {}
                else:
                    d = self.tools.dispatch(name, inp, grace=grace)
                    content, is_error, meta = d["content"], d["is_error"], d.get("meta") or {}
                results.append({"type": "tool_result", "tool_use_id": c["id"], "content": content,
                                **({"is_error": True} if is_error else {})})
                messages.append({"role": "tool", "tool_call_id": c["id"],
                                 "content": ("ERROR: " + str(content)) if is_error else str(content)})
                if meta.get("iteration_end") and not grace:
                    grace = True
                    grace_deadline = self.time_fn() + float(self.cfg.get("grace_minutes", 10)) * 60
                    outcome = {"reason": meta.get("reason", "submit"), "note": meta.get("note", ""), "turns": turns}
            if self.logger:  # one log line for all results of the turn, as for the Sonnet loop's user turn
                self.logger.api(action="message", tag=tag, role="user", content=results)
            if prompt_tokens > self.clear_tokens:
                self._clear_old_tool_outputs(messages, tag)
            if grace and outcome.get("reason") == "end_iteration":
                return outcome
            if grace:
                grace_turns_left -= 1


def _args(raw) -> tuple[dict, str | None]:
    if isinstance(raw, dict):
        return raw, None
    try:
        v = json.loads(raw or "{}")
    except (json.JSONDecodeError, TypeError) as e:
        return {}, str(e)[:200]
    return (v, None) if isinstance(v, dict) else ({}, "arguments must be a JSON object")
