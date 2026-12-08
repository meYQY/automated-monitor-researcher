#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) and
# reads the pipeline's private manifests and writer answers, which are not released (see data_tools/README.md).
"""Round 3 shared helpers: paths, DeepSeek, OpenAI and Anthropic (reader only) calls with ledgers. Keys are read from the keychain and never printed."""
from __future__ import annotations
import datetime as dt, json, subprocess, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
HERE = Path(__file__).resolve().parent
R3 = HERE.parent
OUT = R3.parent
ROOT = OUT.parents[2]
sys.path.insert(0, str(ROOT / "tools" / "synth_loop"))
sys.path.insert(0, str(OUT / "tools"))
import writer_driver as wd  # noqa: E402

DS_CAP = 100.0          # the task's DeepSeek cap, USD
OAI_CAP = 80.0
OAI_MODEL = "gpt-6.1-sol"
OAI_PRICE = None          # (usd per 1M input, cached input, output); set by prices.json
_lock = threading.Lock()
_ds = {}


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def ds_call(role: str, item: str, user: str, system: str = "Answer with one JSON object only.", max_tokens: int = 32000):
    """DeepSeek (V4.1 Flash via tools/synth_loop/writer_driver). Returns parsed JSON or None."""
    if (OUT / "DEEPSEEK_PAUSE").exists():
        return None
    with _lock:
        if not _ds:
            _ds["ledger"] = wd.Ledger(OUT / "ledger_deepseek.jsonl", DS_CAP, wd.PRICES_USD)
            _ds["client"] = wd.deepseek_client(True)
    client, ledger = _ds["client"], _ds["ledger"]
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    reserved = ledger.reserve(client.provider, (len(system) + len(user)) // 3, max_tokens)
    line = {"t": now(), "role": role, "writer": client.provider, "item": item, "input_chars": len(user)}
    try:
        resp = client.complete(messages, max_tokens)
    except Exception as exc:
        ledger.settle(reserved, {**line, "input_tokens": 0, "output_tokens": 0, "usd_est": 0.0,
                                 "outcome": f"api_error:{type(exc).__name__}"})
        return None
    usd = ledger.usd(client.provider, resp["input_tokens"], resp["output_tokens"])
    line.update(model=resp.get("model"), input_tokens=resp["input_tokens"], output_tokens=resp["output_tokens"],
                usd_est=round(usd, 6))
    try:
        d = wd.parse_answer(resp["content"]); line["outcome"] = "ok"
    except Exception:
        d = None; line["outcome"] = "unparseable"
    ledger.settle(reserved, line)
    return d


def _oai_key():
    import os
    return os.environ["OPENAI_API_KEY"]   # we read it from the OS keychain


def oai_spent() -> float:
    f = OUT / "ledger_openai.jsonl"
    return sum(json.loads(l).get("usd_est", 0.0) for l in open(f)) if f.exists() else 0.0


def oai_call(role: str, item: str, messages: list[dict], max_output_tokens: int = 60000, effort: str = "high",
             timeout: int = 1800):
    """OpenAI Responses API. messages: [{"role": "system"|"user"|"assistant", "content": str}]. Returns text or None."""
    prices = json.load(open(R3 / "prices.json"))["openai"]
    if oai_spent() >= OAI_CAP - 3:
        print("OPENAI CAP REACHED", flush=True)
        return None
    body = {"model": OAI_MODEL, "input": messages, "reasoning": {"effort": effort}, "max_output_tokens": max_output_tokens}
    line = {"t": now(), "role": role, "item": item, "model": OAI_MODEL, "effort": effort,
            "input_chars": sum(len(m["content"]) for m in messages)}
    t0 = time.time()
    import requests
    hdr = {"Authorization": "Bearer " + _oai_key(), "Content-Type": "application/json"}

    def fail(outcome, detail=""):
        line.update(outcome=outcome, detail=detail[:300], usd_est=0.0, seconds=round(time.time() - t0))
        with _lock, open(OUT / "ledger_openai.jsonl", "a") as fh:
            fh.write(json.dumps(line) + "\n")
        return None
    try:
        # background mode: the request is queued and polled, so a long reasoning call cannot die on an HTTP timeout
        r = requests.post("https://api.openai.com/v1/responses", json={**body, "background": True}, timeout=120, headers=hdr)
        if r.status_code != 200:
            return fail(f"http_{r.status_code}", r.text)
        d = r.json()
        while d.get("status") in ("queued", "in_progress"):
            if time.time() - t0 > timeout:
                try:
                    requests.post(f"https://api.openai.com/v1/responses/{d['id']}/cancel", timeout=60, headers=hdr)
                except Exception:
                    pass
                return fail("timeout")
            time.sleep(8)
            for _ in range(5):
                try:
                    g = requests.get(f"https://api.openai.com/v1/responses/{d['id']}", timeout=60, headers=hdr)
                    if g.status_code == 200:
                        d = g.json()
                        break
                except Exception:
                    pass
                time.sleep(5)
    except Exception as exc:
        return fail(f"error:{type(exc).__name__}")
    u = d.get("usage") or {}
    tin, tout = u.get("input_tokens", 0), u.get("output_tokens", 0)
    cached = (u.get("input_tokens_details") or {}).get("cached_tokens", 0)
    usd = ((tin - cached) * prices["input"] + cached * prices["cached_input"] + tout * prices["output"]) / 1e6
    text = "".join(c.get("text", "") for o in d.get("output", []) if o.get("type") == "message"
                   for c in o.get("content", []) if c.get("type") == "output_text")
    if not text:
        line["detail"] = json.dumps(d.get("error") or d.get("incomplete_details") or "")[:300]
    line.update(seconds=round(time.time() - t0), input_tokens=tin, cached_tokens=cached, output_tokens=tout,
                reasoning_tokens=(u.get("output_tokens_details") or {}).get("reasoning_tokens"),
                usd_est=round(usd, 5), status=d.get("status"), outcome="ok" if text else "empty")
    with _lock, open(OUT / "ledger_openai.jsonl", "a") as fh:
        fh.write(json.dumps(line) + "\n")
    return text or None


ANT_CAP = 20.0
ANT_MODEL = "claude-opus-5-5"
ANT_PRICE = (4.0, 20.0)          # usd per 1M input / output tokens (no caching is used here)


def _ant_key():
    raise RuntimeError("disabled: the reader ran through the Claude Code CLI, not the API (opus_cli.py, not released)")


def ant_spent() -> float:
    f = OUT / "ledger_anthropic.jsonl"
    return sum(json.loads(l).get("usd_est", 0.0) for l in open(f)) if f.exists() else 0.0


def ant_call(role: str, item: str, system: str, user: str, max_tokens: int = 16000, effort: str = "high", timeout: int = 1800):
    """Claude Opus 5.5 through the official SDK (streaming), as a READER / JUDGE only: it never writes or edits a row.
    Own ledger (ledger_anthropic.jsonl), cap ANT_CAP usd with the guard 3 usd below it. A request the model declines
    (stop_reason "refusal") is recorded and skipped: no rewording, no retry, no fallback to another model.
    Returns the text or None."""
    raise RuntimeError("ant_call is disabled: Opus 5.5 read through the Claude Code CLI (claude -p --model claude-opus-5-5, "
                       "opus_cli.py, not released), not through the API")
    import anthropic
    line = {"t": now(), "role": role, "item": item, "model": ANT_MODEL, "effort": effort, "input_chars": len(system) + len(user)}
    t0 = time.time()

    def done(outcome, detail="", usd=0.0, **kw):
        line.update(outcome=outcome, detail=str(detail)[:300], usd_est=round(usd, 5), seconds=round(time.time() - t0), **kw)
        with _lock, open(OUT / "ledger_anthropic.jsonl", "a") as fh:
            fh.write(json.dumps(line) + "\n")

    with _lock:
        over = ant_spent() >= ANT_CAP - 3
    if over:
        print("ANTHROPIC CAP GUARD REACHED", flush=True)
        done("not sent (cap guard)")
        return None
    try:
        client = anthropic.Anthropic(api_key=_ant_key(), max_retries=3, timeout=timeout)
        with client.messages.stream(model=ANT_MODEL, max_tokens=max_tokens, system=system, thinking={"type": "adaptive"},
                                    output_config={"effort": effort}, messages=[{"role": "user", "content": user}]) as stream:
            msg = stream.get_final_message()
    except anthropic.RateLimitError as e:
        done("rate_limit", getattr(e, "message", "")); return None
    except anthropic.BadRequestError as e:
        done("bad_request", getattr(e, "message", "")); return None
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        done("auth", type(e).__name__); return None
    except anthropic.APIStatusError as e:
        done(f"http_{e.status_code}", getattr(e, "message", "")); return None
    except anthropic.APIConnectionError as e:
        done("connection", type(e).__name__); return None
    except Exception as e:      # anything else (a stream cut half way, ...): recorded, the item is skipped
        done("error:" + type(e).__name__); return None
    u = msg.usage
    tin = (u.input_tokens or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0)
    tout = u.output_tokens or 0
    usd = (tin * ANT_PRICE[0] + tout * ANT_PRICE[1]) / 1e6
    if msg.stop_reason == "refusal":
        sd = getattr(msg, "stop_details", None)
        done("refusal (recorded and skipped)", getattr(sd, "category", None) or "", usd, input_tokens=tin, output_tokens=tout)
        return None
    text = "".join(b.text for b in msg.content if b.type == "text")
    done("ok" if text else "empty", "" if msg.stop_reason == "end_turn" else msg.stop_reason, usd, input_tokens=tin, output_tokens=tout)
    return text or None


def ds_text_call(role: str, item: str, messages: list[dict], max_tokens: int = 60000):
    """DeepSeek as a writer: raw content of one completion (JSON mode), with the ledger. None on failure."""
    if (OUT / "DEEPSEEK_PAUSE").exists():
        return None
    with _lock:
        if not _ds:
            _ds["ledger"] = wd.Ledger(OUT / "ledger_deepseek.jsonl", DS_CAP, wd.PRICES_USD)
            _ds["client"] = wd.deepseek_client(True)
    client, ledger = _ds["client"], _ds["ledger"]
    chars = sum(len(m["content"]) for m in messages)
    reserved = ledger.reserve(client.provider, chars // 3, max_tokens)
    line = {"t": now(), "role": role, "writer": client.provider, "item": item, "input_chars": chars}
    try:
        resp = client.complete(messages, max_tokens)
    except Exception as exc:
        ledger.settle(reserved, {**line, "input_tokens": 0, "output_tokens": 0, "usd_est": 0.0, "outcome": f"api_error:{type(exc).__name__}:{str(exc)[:80]}"})
        return None
    usd = ledger.usd(client.provider, resp["input_tokens"], resp["output_tokens"])
    line.update(model=resp.get("model"), input_tokens=resp["input_tokens"], output_tokens=resp["output_tokens"], usd_est=round(usd, 6),
                outcome="ok" if resp["content"] else "empty")
    ledger.settle(reserved, line)
    return resp["content"] or None
