"""Brain-side DeepSeek V4.1 Flash client (briefing rule 2 / section 4).

The ONE place the real DeepSeek key is used. The `deepseek` tool and the RPC queue worker both call `chat()`:
  - the model is forced to the config's deepseek_model (V4.1 Flash) regardless of what a caller requested;
  - the $50 budget is enforced before the call and charged after; a refused call returns {"error": "budget"};
  - the charge uses the price at call time: config deepseek_prices_cny (official CNY per 1M tokens, PEAK;
    half off-peak, Beijing time outside Mon-Fri 9-12 and 14-18, the brain line's rule) converted with usd_per_cny, so
    off-peak hours stretch the same dollar cap; the rate and the peak flag are logged per call. Without
    deepseek_prices_cny the old fixed USD prices (deepseek_prices) are used;
  - every request and response is logged (rule-2 audit) to deepseek.jsonl.
No judging/labeling policy is enforced here (that is the AMR's rule to follow); we only log so it can be audited.

The HTTP call is injectable (`post_fn`) so tests exercise the budget/logging path against a fake endpoint.
"""
from __future__ import annotations

import json
import urllib.request


def _default_post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class DeepSeekClient:
    def __init__(self, cfg: dict, secrets, budget, logger=None, post_fn=_default_post, time_fn=None):
        import time as _time
        self.time_fn = time_fn or _time.time
        self.cfg = cfg
        self.secrets = secrets
        self.budget = budget
        self.logger = logger
        self.post_fn = post_fn
        # the channel (endpoint, model, key name, extra body, prices, peak rule): evaluator/api_provider.py, the same
        # reader as the scoring gateway's, so a change of channel is one config edit for tool and scoring alike
        from api_provider import settings
        ch = settings(cfg)
        self.base_url, self.model, self.key_name = ch["base_url"], ch["model"], ch["key_name"]
        self.extra, self.peak_rule = ch["extra_body"], ch["peak_rule"]
        self.prices = cfg.get("deepseek_prices", {"input": 0.28, "cache_hit": 0.028, "output": 0.42})
        # {hit, miss, out} PEAK CNY per 1M tokens (converted from USD by api_provider when the price list is in USD)
        self.prices_cny = ch["prices_cny"] if cfg.get("deepseek_prices_cny") else None
        self.usd_per_cny = ch["usd_per_cny"]

    def _cost_detail(self, usage: dict) -> tuple[float, dict]:
        hit = usage.get("prompt_cache_hit_tokens", 0) or 0
        miss = usage.get("prompt_cache_miss_tokens")
        if miss is None:
            miss = (usage.get("prompt_tokens", 0) or 0) - hit
        out = usage.get("completion_tokens", 0) or 0
        if self.prices_cny:
            from api_provider import price_factor
            f = price_factor(self.peak_rule, self.time_fn())
            peak = f == 1.0
            p = self.prices_cny
            cny = f * (miss * p["miss"] + hit * p["hit"] + out * p["out"]) / 1e6
            return cny * self.usd_per_cny, {"cny": round(cny, 6), "usd_per_cny": self.usd_per_cny, "peak": peak}
        p = self.prices
        return (miss * p["input"] + hit * p.get("cache_hit", p["input"]) + out * p["output"]) / 1e6, {"fixed_usd": True}

    def _cost(self, usage: dict) -> float:
        return self._cost_detail(usage)[0]

    def chat(self, body: dict, tag: str = "tool") -> dict:
        """Forward one OpenAI chat-completions body. Returns the OpenAI response, or {"error": ...}."""
        if self.cfg.get("monitor_provider") == "claude":   # monitor_provider claude: the monitor model is Claude
            from claude_monitor import chat as claude_chat
            return claude_chat(self, body, tag)
        if not self.budget.can_spend_deepseek():
            if self.logger:
                self.logger.deepseek(tag=tag, action="refused_budget", spent=self.budget.deepseek_spent())
            return {"error": "deepseek budget exhausted"}
        out = dict(body)
        out.update(self.extra)  # channel-level fields (e.g. OpenRouter provider pinning) win over the caller's
        out["model"] = self.model  # forced
        out.pop("stream_options", None)
        out["stream"] = False  # we parse one JSON body (a streamed reply would be billed upstream but not here)
        try:
            key = self.secrets.require(self.key_name)
        except RuntimeError as e:
            return {"error": str(e)}
        reservation = None
        if self.cfg.get("monitor_backend") == "deepseek_api":
            import uuid
            reservation = "tool:" + uuid.uuid4().hex
            # UTF-8 bytes upper-bound prompt tokens; peak input/output rates.
            rates = self.prices_cny or {"miss": 2., "hit": .04, "out": 8.}
            estimate = (len(json.dumps(out["messages"], ensure_ascii=False).encode()) * rates["miss"]
                        + int(out.get("max_tokens") or 32768) * rates["out"]) / 1e6 * self.usd_per_cny
            try:
                self.budget.reserve_deepseek(reservation, estimate)
            except ValueError as e:
                return {"error": str(e)}
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        try:  # concurrent: deepseek_batch relies on many requests in flight (billing has its own lock in Budget)
            resp = self.post_fn(f"{self.base_url}/chat/completions", headers, out, 1800)
        except Exception as e:
            if reservation:   # nothing came back: released uncharged, as the base client charges nothing on errors
                self.budget.settle_deepseek(reservation, 0.0)
            if self.logger:
                self.logger.deepseek(tag=tag, action="error", error=str(e), model=self.model)
            return {"error": f"deepseek request failed: {e}"}
        usage = resp.get("usage") if isinstance(resp, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        try:
            cost, detail = self._cost_detail(usage)
        except (TypeError, ValueError, KeyError):
            cost, detail = 0.0, {}
        self.budget.settle_deepseek(reservation, cost) if reservation else self.budget.charge_deepseek(cost, tag=tag, **detail)
        if self.logger:  # full request + response (rule-2 audit), minus the key (never in `out`/headers here)
            self.logger.deepseek(tag=tag, action="ok", model=self.model, request=out, response=resp,
                                  usage=usage, usd=cost, **detail)
        return resp

    def tool(self, messages: list[dict], max_tokens: int = 16384, temperature: float | None = None, **params) -> dict:
        """The `deepseek` brain tool: returns {"content", "usage", "cost"} or {"error"}."""
        body = {"messages": messages, "max_tokens": max_tokens, **params}
        if temperature is not None:
            body["temperature"] = temperature
        resp = self.chat(body, tag="tool")
        if resp.get("error"):
            return resp
        try:
            content = resp["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return {"error": "malformed monitor-model response"}
        return {"content": content, "usage": resp.get("usage", {}),
                "remaining_usd": round(self.budget.deepseek_remaining(), 4)}
