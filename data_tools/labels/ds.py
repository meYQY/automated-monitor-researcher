"""DeepSeek (deepseek-flash, V4.1) client with usage accounting and a hard budget guard.

Key: macOS Keychain service `deepseek-api-key` (never printed). Every call appends one line to
data/work/ds_usage.jsonl (tag, tokens, estimated CNY). `spent()` sums it; calls refuse once the
estimate would pass BUDGET_CNY.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
from common import WORK

URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
BUDGET_CNY = 500.0
USAGE = WORK / "ds_usage.jsonl"
# CNY per 1M tokens, conservative (upper end of the published ranges); off-peak = half.
PRICE_PEAK = {"miss": 2.0, "hit": 0.04, "out": 8.0}
_lock = threading.Lock()
_key = None


def _api_key() -> str:
    global _key
    if _key is None:
        _key = subprocess.run(["security", "find-generic-password", "-s", "deepseek-api-key", "-w"],
                              capture_output=True, text=True, check=True).stdout.strip()
    return _key


def off_peak(now: dt.datetime | None = None) -> bool:
    """Beijing 18:00-09:00 or weekend."""
    bj = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone(dt.timedelta(hours=8)))
    return bj.weekday() >= 5 or bj.hour >= 18 or bj.hour < 9


def cost(usage: dict, offpeak: bool) -> float:
    hit = usage.get("prompt_cache_hit_tokens", 0) or 0
    miss = usage.get("prompt_cache_miss_tokens", (usage.get("prompt_tokens", 0) or 0) - hit) or 0
    out = usage.get("completion_tokens", 0) or 0
    f = 0.5 if offpeak else 1.0
    return f * (miss * PRICE_PEAK["miss"] + hit * PRICE_PEAK["hit"] + out * PRICE_PEAK["out"]) / 1e6


def spent() -> float:
    if not USAGE.exists():
        return 0.0
    return sum(json.loads(l)["cny"] for l in open(USAGE) if l.strip())


def balance() -> float:
    r = requests.get("https://api.deepseek.com/user/balance", headers={"Authorization": f"Bearer {_api_key()}"},
                     timeout=30)
    return float(r.json()["balance_infos"][0]["total_balance"])


def chat(messages: list[dict], tag: str, max_tokens: int = 32000, effort: str | None = None,
         temperature: float | None = None, json_mode: bool = False, retries: int = 4) -> dict:
    """Returns {"content", "reasoning", "usage", "cny"}. Raises RuntimeError when over budget."""
    if spent() >= BUDGET_CNY:
        raise RuntimeError(f"DeepSeek budget reached ({spent():.2f} CNY)")
    body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens}
    if effort:
        body["reasoning_effort"] = effort
    if temperature is not None:
        body["temperature"] = temperature
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    err = None
    for i in range(retries):
        try:
            r = requests.post(URL, json=body, timeout=1800,
                              headers={"Authorization": f"Bearer {_api_key()}", "Content-Type": "application/json"})
            if r.status_code == 200:
                d = r.json()
                msg = d["choices"][0]["message"]
                u = d.get("usage", {})
                op = off_peak()
                c = cost(u, op)
                with _lock:
                    with open(USAGE, "a") as f:
                        f.write(json.dumps({"t": dt.datetime.now().isoformat(timespec="seconds"), "tag": tag,
                                            "usage": u, "offpeak": op, "cny": round(c, 5)}) + "\n")
                return {"content": msg.get("content") or "", "reasoning": msg.get("reasoning_content") or "",
                        "usage": u, "cny": c, "finish": d["choices"][0].get("finish_reason")}
            err = f"HTTP {r.status_code}: {r.text[:300]}"
            if r.status_code in (400, 401, 402, 422):
                break
        except requests.RequestException as e:
            err = repr(e)[:300]
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"DeepSeek call failed ({tag}): {err}")


def batch(jobs: list[tuple], fn, workers: int = 8) -> list:
    """Run fn(*job) concurrently; exceptions are returned as {"error": str}."""
    def wrap(job):
        try:
            return fn(*job)
        except Exception as e:  # noqa: BLE001
            return {"error": repr(e)[:500]}
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(wrap, jobs))
