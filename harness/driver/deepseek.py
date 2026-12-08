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
        self.base_url = cfg.get("deepseek_base_url", "https://api.deepseek.com/v1").rstrip("/")
        self.model = cfg.get("deepseek_model", "deepseek-flash")
        self.prices = cfg.get("deepseek_prices", {"input": 0.28, "cache_hit": 0.028, "output": 0.42})
        self.prices_cny = cfg.get("deepseek_prices_cny")  # {hit, miss, out} PEAK CNY per 1M tokens
        self.usd_per_cny = float(cfg.get("usd_per_cny", (cfg.get("brain") or {}).get("usd_per_cny", 0.14)))

    def _cost_detail(self, usage: dict) -> tuple[float, dict]:
        hit = usage.get("prompt_cache_hit_tokens", 0) or 0
        miss = usage.get("prompt_cache_miss_tokens")
        if miss is None:
            miss = (usage.get("prompt_tokens", 0) or 0) - hit
        out = usage.get("completion_tokens", 0) or 0
        if self.prices_cny:
            from agent_deepseek import beijing_peak
            peak = beijing_peak(self.time_fn())
            p = self.prices_cny
            cny = (1.0 if peak else 0.5) * (miss * p["miss"] + hit * p["hit"] + out * p["out"]) / 1e6
            return cny * self.usd_per_cny, {"cny": round(cny, 6), "usd_per_cny": self.usd_per_cny, "peak": peak}
        p = self.prices
        return (miss * p["input"] + hit * p.get("cache_hit", p["input"]) + out * p["output"]) / 1e6, {"fixed_usd": True}

    def _cost(self, usage: dict) -> float:
        return self._cost_detail(usage)[0]

    def chat(self, body: dict, tag: str = "tool") -> dict:
        """Forward one OpenAI chat-completions body. Returns the OpenAI response, or {"error": ...}."""
        if not self.budget.can_spend_deepseek():
            if self.logger:
                self.logger.deepseek(tag=tag, action="refused_budget", spent=self.budget.deepseek_spent())
            return {"error": "deepseek budget exhausted"}
        out = dict(body)
        out["model"] = self.model  # forced
        out.pop("stream_options", None)
        out["stream"] = False  # we parse one JSON body (a streamed reply would be billed upstream but not here)
        try:
            key = self.secrets.require("deepseek_key")
        except RuntimeError as e:
            return {"error": str(e)}
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        try:  # concurrent: deepseek_batch relies on many requests in flight (billing has its own lock in Budget)
            resp = self.post_fn(f"{self.base_url}/chat/completions", headers, out, 1800)
        except Exception as e:
            if self.logger:
                self.logger.deepseek(tag=tag, action="error", error=str(e), model=self.model)
            return {"error": f"deepseek request failed: {e}"}
        usage = resp.get("usage") if isinstance(resp, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        try:
            cost, detail = self._cost_detail(usage)
        except (TypeError, ValueError, KeyError):
            cost, detail = 0.0, {}
        self.budget.charge_deepseek(cost, tag=tag, **detail)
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
            return {"error": "malformed DeepSeek response"}
        return {"content": content, "usage": resp.get("usage", {}),
                "remaining_usd": round(self.budget.deepseek_remaining(), 4)}
