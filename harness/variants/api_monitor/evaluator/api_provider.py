"""The DeepSeek channel as configuration: endpoint, model, which key, provider pinning, price list and peak rule.

One reader for every DeepSeek caller of an API-monitor run (the scoring gateway via api_launch.prepare, the researcher's
`deepseek` tool in driver/deepseek.py, posthoc/batch.py), so a change of channel (DeepSeek's own CNY account today; a
USD-billed account or OpenRouter pinned to DeepSeek later) is a config edit, not a code edit. The defaults are today's
channel. Config keys (all optional):

  deepseek_base_url        OpenAI-compatible endpoint, default https://api.deepseek.com/v1
                           (OpenRouter: https://openrouter.ai/api/v1)
  deepseek_model           the one model every call is forced to (OpenRouter names it e.g. deepseek/<model>)
  deepseek_key_name        file name of the key under secrets_dir (cluster) or keychain service name (Mac), default
                           deepseek_key; the key is read host-side only and never written anywhere
  deepseek_extra_body      JSON object merged into every request body under the call's own fields; for OpenRouter
                           pinned to DeepSeek's own endpoint: {provider: {order: [deepseek], allow_fallbacks: false}}
  deepseek_prices_cny      PEAK prices per 1M tokens {miss, hit, out}, in deepseek_price_currency (default CNY)
  deepseek_price_currency  CNY or USD; USD prices are converted with deepseek_usd_per_cny, so ledgers stay in CNY
  deepseek_peak_rule       beijing (DeepSeek's: full price Mon-Fri 9-12 and 14-18 Beijing time, half otherwise) or
                           flat (one price at all hours, e.g. a USD channel without an off-peak discount)
  deepseek_usd_per_cny     the rate the USD budget uses, default 0.14

Switching channel is not implemented beyond reading these keys: after a switch, re-run the zero-shot reference and
compare scores (and check that the channel returns logprobs) before a run uses it.
"""
from __future__ import annotations

import datetime as dt
import math

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_PRICES_CNY = {"miss": 2.0, "hit": 0.04, "out": 8.0}   # DeepSeek V4.1 Flash, official peak CNY per 1M tokens
PEAK_RULES = ("beijing", "flat")


def beijing_peak(now: float) -> bool:
    """DeepSeek's peak hours: Mon-Fri 9-12 and 14-18 Beijing time (= US Eastern 20-23 and 01-05, Sun evening to Fri
    morning; the rule of driver/agent_deepseek.py). Holidays are not modelled (they count as peak)."""
    t = dt.datetime.fromtimestamp(now, dt.timezone(dt.timedelta(hours=8)))
    return t.weekday() < 5 and (9 <= t.hour < 12 or 14 <= t.hour < 18)


def price_factor(rule: str, now: float) -> float:
    """1.0 at full price, 0.5 in DeepSeek's off-peak hours (rule beijing); always 1.0 for rule flat."""
    if rule not in PEAK_RULES:
        raise ValueError(f"deepseek_peak_rule must be one of {PEAK_RULES}")
    return 1.0 if rule == "flat" or beijing_peak(now) else 0.5


def settings(cfg: dict) -> dict:
    """The channel of a config, validated, prices in CNY. Raises ValueError on a malformed entry."""
    usd_per_cny = float(cfg.get("deepseek_usd_per_cny", cfg.get("usd_per_cny", 0.14)))
    if not (math.isfinite(usd_per_cny) and usd_per_cny > 0):
        raise ValueError("deepseek_usd_per_cny must be positive")
    currency = str(cfg.get("deepseek_price_currency", "CNY")).upper()
    if currency not in ("CNY", "USD"):
        raise ValueError("deepseek_price_currency must be CNY or USD")
    raw = dict(cfg.get("deepseek_prices_cny") or DEFAULT_PRICES_CNY)
    if set(raw) != {"miss", "hit", "out"}:
        raise ValueError("deepseek_prices_cny needs exactly miss, hit and out")
    prices = {k: float(v) / (usd_per_cny if currency == "USD" else 1.0) for k, v in raw.items()}
    if not all(math.isfinite(v) and v >= 0 for v in prices.values()):
        raise ValueError("deepseek prices must be non-negative numbers")
    extra = cfg.get("deepseek_extra_body") or {}
    if not isinstance(extra, dict):
        raise ValueError("deepseek_extra_body must be a mapping")
    bad = sorted(set(extra) & {"model", "messages", "max_tokens", "stream", "logprobs", "top_logprobs"})
    if bad:
        raise ValueError(f"deepseek_extra_body may not set {bad} (the call sets them)")
    rule = str(cfg.get("deepseek_peak_rule", "beijing"))
    price_factor(rule, 0.0)   # validates the rule
    key_name = str(cfg.get("deepseek_key_name", "deepseek_key"))
    if not key_name or "/" in key_name or key_name.startswith("."):
        raise ValueError("deepseek_key_name must be a plain file / keychain service name")
    return {"base_url": str(cfg.get("deepseek_base_url", DEFAULT_BASE_URL)).rstrip("/"),
            "model": str(cfg.get("deepseek_model", "deepseek-flash")), "key_name": key_name,
            "extra_body": extra, "prices_cny": prices, "price_currency": currency, "peak_rule": rule,
            "usd_per_cny": usd_per_cny}
