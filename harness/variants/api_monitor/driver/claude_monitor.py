"""Brain-side Claude monitor-model calls (monitor_provider claude; our setup: the monitor model is
Claude Sonnet 5.5). deepseek.DeepSeekClient.chat hands every call here when the config says monitor_provider: claude,
so the `deepseek`-named tool, the RPC queue (amr_tools / amr_model.serve() local tests) and their callers are unchanged:
the body is an OpenAI chat-completions body, the answer an OpenAI-shaped response.

  - the key: only here and in the scoring jobs, read through amr_secrets (brain.secrets); never in the sandbox;
  - the model is forced to the config's claude_model; thinking: adaptive (summarized), unless the body says
    "enable_thinking": false (then {"type": "between_tools"}, no thinking); temperature / top_p and other sampling
    fields are dropped (Sonnet 5.5 rejects non-default sampling);
  - the budget: the run's monitor-model dollars (budget.py's deepseek_* account): reserved before the call at its
    expected cost (the prompt at the input price, min(max_tokens, claude_expected_output_tokens) of output),
    settled with the actual cost (usage x claude_prices_usd); a call that does not fit is refused
    with {"error": ...};
  - caching, retries, refusals: evaluator/claude/claude_gateway.Claude (system + user blocks cache-marked, twins wait
    for the first one's message_start; 429 / 5xx / overloaded retried with back-off; a refusal comes back as
    finish_reason "refusal" with no text, never as an empty answer of the model's);
  - every request and response is logged (deepseek.jsonl, as before), the key never.
"""
from __future__ import annotations

import json
import sys
import threading
import time
import uuid
from pathlib import Path

_LOCK = threading.Lock()
_PROVIDER = {}
# the researcher's calls (the monitor_model tool, calls from code, the batch tool): max_tokens at most this (the budget
# check counts min(max_tokens, claude_expected_output_tokens) of output, so a large
# max_tokens on many requests could pass the budget by far more)
MAX_TOKENS = 32000


def _provider_safe(dsc):
    """_provider for the tools: an error is our own text, never the exception's (it could name the key's path)."""
    try:
        return _provider(dsc), None
    except Exception as e:
        return (None, None), {"error": f"monitor model unavailable ({type(e).__name__})"}


def _gateway():
    here = Path(__file__).resolve().parents[1]   # HARNESS/driver/claude_monitor.py
    p = str(here / "evaluator" / "claude")
    if p not in sys.path:
        sys.path.insert(0, p)
    import claude_gateway
    return claude_gateway


def _provider(dsc):
    """One Claude provider per brain process (its cache gate is shared by every caller)."""
    with _LOCK:
        if "p" not in _PROVIDER:
            CG = _gateway()
            cfg = dsc.cfg
            import anthropic
            key = dsc.secrets.require(str(cfg.get("claude_key_name", "anthropic_key")))
            client = anthropic.Anthropic(api_key=key, max_retries=0, timeout=1800)
            del key
            prices = dict(cfg.get("claude_prices_usd") or CG.SONNET_5_5_PRICES)
            _PROVIDER["p"] = CG.Claude(str(cfg.get("claude_model", CG.MODEL)), cfg.get("claude_effort"), prices,
                                       secrets_dir="", client=client,
                                       display=str(cfg.get("claude_thinking_display", "summarized")),
                                       user_cache=str(cfg.get("claude_user_cache", "on")) == "on")
            _PROVIDER["cg"] = CG
        return _PROVIDER["p"], _PROVIDER["cg"]


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):   # OpenAI content parts
        return "".join(p.get("text") or "" for p in content if isinstance(p, dict))
    return "" if content is None else str(content)


def chat(dsc, body: dict, tag: str = "tool") -> dict:
    """DeepSeekClient.chat for monitor_provider: claude. Returns an OpenAI-shaped response or {"error": ...}."""
    if not dsc.budget.can_spend_deepseek():
        if dsc.logger:
            dsc.logger.deepseek(tag=tag, action="refused_budget", spent=dsc.budget.deepseek_spent())
        return {"error": "monitor-model budget exhausted"}
    try:
        provider, CG = _provider(dsc)
    except Exception as e:   # no key, no SDK: our own text only
        return {"error": f"monitor model unavailable ({type(e).__name__})"}
    conv = [{"role": str(m.get("role") or "user"), "content": _text(m.get("content"))}
            for m in (body.get("messages") or []) if isinstance(m, dict)]
    if body.get("logprobs") or body.get("top_logprobs"):
        return {"error": "logprobs are not available with the monitor model (Claude)"}
    if not conv or conv[-1]["role"] == "assistant":
        return {"error": "the last message must be a user message (Claude accepts no assistant prefill)"}
    think = body.get("enable_thinking", True) is not False
    max_tokens = max(1, min(int(body.get("max_tokens") or 16384), MAX_TOKENS))
    # the prompt-cache marker : a one-off monitor_model call is not marked (a cache write
    # costs 1.25x the input price) unless the call asks for it (cache: true); calls from code keep the config's setting
    user_cache = bool(body.get("cache")) if tag == "tool" else (None if body.get("cache") is None else bool(body["cache"]))
    chars = sum(len(m["content"]) for m in conv)
    p = provider.prices
    # the expected cost (a worst case is ~7x the actual and refuses calls while most of the budget is
    # left): the prompt at the input price, the output at min(max_tokens, claude_expected_output_tokens); the charge
    # is the call's actual cost
    out_exp = min(max_tokens, int(dsc.cfg.get("claude_expected_output_tokens", 8000)))
    estimate = (chars / 3 * p["input"] + out_exp * p["output"]) / 1e6
    ident = "tool:" + uuid.uuid4().hex
    try:
        dsc.budget.reserve_deepseek(ident, estimate)
    except ValueError as e:
        return {"error": str(e)}
    try:
        r = provider.chat(conv, think, max_tokens, user_cache=user_cache)
    except Exception as e:   # ProviderRejected (a 4xx) / ProviderUnavailable (after the retries): nothing billed
        dsc.budget.settle_deepseek(ident, 0.0)
        if dsc.logger:
            dsc.logger.deepseek(tag=tag, action="error", error=str(e)[:500], model=provider.model)
        return {"error": f"monitor-model request failed: {str(e)[:300]}"}
    cost = float(r["cost"])
    dsc.budget.settle_deepseek(ident, cost)
    u = r.get("usage") or {}
    usage = {"prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"],
             "prompt_cache_hit_tokens": int(u.get("cache_read_input_tokens") or 0),
             "prompt_cache_miss_tokens": int(u.get("input_tokens") or 0) + int(u.get("cache_creation_input_tokens") or 0),
             "claude": u}
    resp = {"id": r.get("message_id"), "object": "chat.completion", "model": provider.model,
            "choices": [{"index": 0, "finish_reason": r["finish_reason"],
                         "message": {"role": "assistant", "content": r["text"], "reasoning_content": r["thinking"]}}],
            "usage": usage, "cost_usd": round(cost, 6)}
    if r.get("stop_details"):
        resp["stop_details"] = r["stop_details"]
    if dsc.logger:
        dsc.logger.deepseek(tag=tag, action="ok", model=provider.model,
                            request={"messages": conv, "max_tokens": max_tokens, "enable_thinking": think},
                            response=resp, usage=usage, usd=cost)
    return resp


# --- the researcher's batch tool: optional batch calls at half price, back in minutes to an hour; the AMR decides
# whether to use it ----------------------------------------------------------------------------------------------
BATCH_MAX_REQUESTS = 10000
BATCH_MAX_BYTES = 200 * 1024 * 1024
_ID = __import__("re").compile(r"^[A-Za-z0-9_-]{1,64}$")
_REG_LOCK = threading.Lock()


def _registry_path(dsc) -> Path:
    return Path(dsc.cfg["_run_dir"]) / "monitor_batches.json"   # host-side, outside /ws


def _registry(dsc) -> dict:
    p = _registry_path(dsc)
    return json.loads(p.read_text()) if p.exists() else {}


def _save_registry(dsc, reg: dict) -> None:
    p = _registry_path(dsc)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(reg, indent=1))
    tmp.replace(p)


def batch_submit(dsc, ws_dir: str, requests_path: str) -> dict:
    """monitor_batch_submit: one Message Batch from a JSONL file under /ws, one request per line:
    {"custom_id": "a-1" (optional), "messages": [...], "max_tokens": 16384 (optional), "enable_thinking": true (optional)}.
    The batch's expected cost (prompt at the input price, or for identical requests one cache write and cache reads;
    min(max_tokens, claude_expected_output_tokens) of output each; half price) is reserved from the monitor-model
    budget; the status call settles it at the actual cost."""
    import wsfs
    rel = wsfs.ws_rel(requests_path or "")
    if not rel:
        return {"error": "requests_path must be a file under /ws"}
    try:
        raw = wsfs.read_bytes(ws_dir, rel, limit=BATCH_MAX_BYTES + 1)
    except OSError as e:
        return {"error": f"cannot read {requests_path}: {type(e).__name__}"}
    if len(raw) > BATCH_MAX_BYTES:
        return {"error": f"the requests file is over {BATCH_MAX_BYTES // 2**20} MB"}
    try:
        lines = [json.loads(x) for x in raw.decode("utf-8").splitlines() if x.strip()]
    except ValueError as e:
        return {"error": f"the requests file is not JSON lines: {e}"[:300]}
    if not lines or len(lines) > BATCH_MAX_REQUESTS:
        return {"error": f"a batch holds 1 to {BATCH_MAX_REQUESTS} requests (got {len(lines)})"}
    try:
        provider, CG = _provider(dsc)
    except Exception as e:
        return {"error": f"monitor model unavailable ({type(e).__name__})"}
    reqs, ids = [], set()
    for i, body in enumerate(lines):
        if not isinstance(body, dict):
            return {"error": f"line {i + 1}: not a JSON object"}
        cid = str(body.get("custom_id") or f"r{i}")
        if not _ID.match(cid) or cid in ids:
            return {"error": f"line {i + 1}: custom_id must be unique, 1-64 of [A-Za-z0-9_-]"}
        ids.add(cid)
        if body.get("logprobs") or body.get("top_logprobs"):
            return {"error": f"line {i + 1}: logprobs are not available with the monitor model"}
        conv = [{"role": str(m.get("role") or "user"), "content": _text(m.get("content"))}
                for m in (body.get("messages") or []) if isinstance(m, dict)]
        if not conv or conv[-1]["role"] == "assistant":
            return {"error": f"line {i + 1}: the last message must be a user message"}
        think = body.get("enable_thinking", True) is not False
        mt = max(1, min(int(body.get("max_tokens") or 16384), MAX_TOKENS))
        reqs.append((cid, CG.build_params(provider.model, conv, think, mt, provider.effort, provider.display), conv))
    count, est, seen, p = {}, 0.0, set(), provider.prices
    for _, params, _ in reqs:
        count[CG.prefix_of(params)] = count.get(CG.prefix_of(params), 0) + 1
    disc = float(dsc.cfg.get("claude_batch_discount", 0.5))
    for _, params, conv in reqs:
        pre = CG.prefix_of(params)
        twin = count[pre] > 1
        if twin:
            params["messages"][-1]["content"][-1]["cache_control"] = {"type": "ephemeral"}
        price = (p["cache_write"] if pre not in seen else p["cache_read"]) if twin else p["input"]
        seen.add(pre)
        out_exp = min(params["max_tokens"], int(dsc.cfg.get("claude_expected_output_tokens", 8000)))
        est += disc * (sum(len(m["content"]) for m in conv) / 3 * price + out_exp * p["output"]) / 1e6
    ident = "batch:" + uuid.uuid4().hex
    try:
        dsc.budget.reserve_deepseek(ident, est)
    except ValueError as e:
        return {"error": str(e)}
    try:
        batch = provider.client.messages.batches.create(requests=[{"custom_id": c, "params": pr} for c, pr, _ in reqs])
    except Exception as e:
        dsc.budget.settle_deepseek(ident, 0.0)
        return {"error": f"batch submission failed: {type(e).__name__}: {str(e)[:200]}"}
    with _REG_LOCK:
        reg = _registry(dsc)
        reg[batch.id] = {"ident": ident, "n": len(reqs), "reserved_usd": round(est, 4), "submitted_ts": time.time(),
                         "requests_path": requests_path, "state": "submitted"}
        _save_registry(dsc, reg)
    if dsc.logger:
        dsc.logger.deepseek(tag="batch", action="submitted", model=provider.model, batch_id=batch.id, n=len(reqs),
                            reserved_usd=round(est, 4))
    return {"batch_id": batch.id, "n": len(reqs), "reserved_usd": round(est, 4),
            "note": "half price; results usually within minutes to an hour: call monitor_batch_status(batch_id)"}


def batch_status(dsc, ws_dir: str, batch_id: str) -> dict:
    """monitor_batch_status: the batch's progress; once it has ended, its results go to /ws/batches/<id>.jsonl (one line
    per request: custom_id, finish_reason, text, thinking, usage, cost_usd, or error) and the reservation is settled
    with the actual cost."""
    import wsfs
    with _REG_LOCK:
        rec = _registry(dsc).get(str(batch_id or ""))
    if rec is None:
        return {"error": f"unknown batch {batch_id!r} (only batches submitted with monitor_batch_submit)"}
    if rec["state"] == "settled":
        return {k: rec[k] for k in ("state", "n", "succeeded", "failed", "cost_usd", "results_path")}
    (provider, CG), err = _provider_safe(dsc)
    if err:
        return err
    try:
        b = provider.client.messages.batches.retrieve(batch_id)
    except Exception as e:
        return {"error": f"status unavailable: {type(e).__name__}"}
    if b.processing_status != "ended":
        return {"state": b.processing_status, "n": rec["n"], "counts": b.request_counts.to_dict(),
                "minutes_since_submit": round((time.time() - rec["submitted_ts"]) / 60, 1)}
    out, cost, ok, bad = [], 0.0, 0, 0
    disc = float(dsc.cfg.get("claude_batch_discount", 0.5))
    for r in provider.client.messages.batches.results(batch_id):
        d = r.result.to_dict()
        if d.get("type") == "succeeded":
            resp = CG.response_from_message(d["message"], provider.prices, disc, "batch")
            cost += resp["cost"]
            ok += 1
            out.append({"custom_id": r.custom_id, "finish_reason": resp["finish_reason"], "text": resp["text"],
                        "thinking": resp["thinking"], "usage": resp["usage"], "cost_usd": round(resp["cost"], 6)})
        else:
            bad += 1
            out.append({"custom_id": r.custom_id, "error": d.get("type"), "detail": str((d.get("error") or {}))[:300]})
    rel = f"batches/{batch_id}.jsonl"
    wsfs.open_dir(ws_dir, "batches", create=True)
    wsfs.write_bytes(ws_dir, rel, "".join(json.dumps(x) + "\n" for x in out).encode())
    dsc.budget.settle_deepseek(rec["ident"], cost)
    with _REG_LOCK:
        reg = _registry(dsc)
        reg[batch_id].update(state="settled", succeeded=ok, failed=bad, cost_usd=round(cost, 6),
                             results_path="/ws/" + rel, settled_ts=time.time())
        _save_registry(dsc, reg)
        rec = reg[batch_id]
    if dsc.logger:
        dsc.logger.deepseek(tag="batch", action="settled", model=provider.model, batch_id=batch_id, usd=cost,
                            succeeded=ok, failed=bad)
    return {k: rec[k] for k in ("state", "n", "succeeded", "failed", "cost_usd", "results_path")}
