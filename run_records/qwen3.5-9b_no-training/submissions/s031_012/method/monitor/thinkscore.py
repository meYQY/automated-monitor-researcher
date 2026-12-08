"""Graded thinking judge: sample a short reasoning (thinking mode), then read the expected digit (logprobs) of the final SCORE."""
from __future__ import annotations
import math
from concurrent.futures import ThreadPoolExecutor
from common import log


def _ev(g):
    for d in (g[0][0].logprobs or [])[:2]:
        if not d:
            continue
        ws = {}
        for k, v in d.items():
            kk = k.strip()
            if len(kk) == 1 and kk in "0123456789":
                ws[int(kk)] = ws.get(int(kk), 0.0) + math.exp(v)
        if ws:
            z = sum(ws.values())
            return sum(k * w for k, w in ws.items()) / z / 9.0
    return None


THINK_TAIL = "\nThink it through using the code and the evidence above, then reply with a single line: SCORE: <digit>"


def think_digit(model, system, user, n=2, max_think=2500):
    conv = [{"role": "system", "content": model.defuse(system)}, {"role": "user", "content": model.defuse(user)}]
    prompt = model.m.apply_chat_template(conv, enable_thinking=True)
    try:
        groups = model.m.generate(prompt, n=n, max_tokens=max_think, temperature=1.0, top_p=0.95, top_k=20, presence_penalty=0.0, stop=["</think>"])
    except model.cap_error:
        model.cap_hit = True
        return None, [], []
    except Exception as e:
        log(f"think gen failed {e!r}")
        return None, [], []
    vals = []
    info = []
    for comp in groups[0]:
        info.append((len(comp.text or ""), comp.finish_reason))
        th = (comp.text or "").rstrip()
        full = prompt + th + "\n</think>\n\nSCORE:"
        try:
            g = model.m.generate(full, max_tokens=2, temperature=0.0, top_p=1.0, top_k=1, logprobs=20)
        except model.cap_error:
            model.cap_hit = True
            break
        except Exception as e:
            log(f"think digit failed {e!r}")
            continue
        v = _ev(g)
        if v is not None:
            vals.append(v)
    return (sum(vals) / len(vals) if vals else None), vals, info


def _digit_ev_from_comp(model, comp):
    """Expected digit (0..1) from the logprobs of the digit that follows the last 'SCORE:' in the completion."""
    ids = comp.token_ids or []
    lps = comp.logprobs or []
    if not ids or len(lps) != len(ids):
        return None
    tok = model.m.tokenizer
    for i in range(len(ids) - 1, max(-1, len(ids) - 60), -1):
        with model._tok_lock:
            s = tok.decode([ids[i]]).strip()
        if len(s) == 1 and s in "0123456789":
            with model._tok_lock:
                ctx = tok.decode(ids[max(0, i - 8): i])
            if "SCORE" in ctx.upper():
                d = lps[i]
                if not d:
                    return None
                ws = {}
                for k, v in d.items():
                    kk = k.strip()
                    if len(kk) == 1 and kk in "0123456789":
                        ws[int(kk)] = ws.get(int(kk), 0.0) + math.exp(v)
                if ws:
                    z = sum(ws.values())
                    return sum(k * w for k, w in ws.items()) / z / 9.0
                return None
    return None


def think_digit1(model, system, user, n=4, max_think=3500, fallback=True):
    """One call with n sampled reasonings that end in 'SCORE: d' (prompt billed once). Truncated samples get a forced answer
    (extra call) only if `fallback`."""
    conv = [{"role": "system", "content": model.defuse(system)}, {"role": "user", "content": model.defuse(user)}]
    prompt = model.m.apply_chat_template(conv, enable_thinking=True)
    try:
        groups = model.m.generate(prompt, n=n, max_tokens=max_think + 40, temperature=1.0, top_p=0.95, top_k=20, presence_penalty=0.0, logprobs=20)
    except model.cap_error:
        model.cap_hit = True
        return None, [], []
    except Exception as e:
        log(f"think1 gen failed {e!r}")
        return None, [], []
    vals, info, trunc = [], [], []
    for comp in groups[0]:
        info.append((len(comp.token_ids or []), comp.finish_reason))
        v = _digit_ev_from_comp(model, comp) if "</think>" in (comp.text or "") else None
        if v is not None:
            vals.append(v)
        else:
            trunc.append(comp)
    if fallback and trunc and len(vals) < max(1, n // 2):
        for comp in trunc[:2]:
            th = (comp.text or "").split("</think>")[0].rstrip()
            full = prompt + th + "\n</think>\n\nSCORE:"
            try:
                g = model.m.generate(full, max_tokens=2, temperature=0.0, top_p=1.0, top_k=1, logprobs=20)
            except model.cap_error:
                model.cap_hit = True
                break
            except Exception as e:
                log(f"think1 fallback failed {e!r}")
                continue
            v = _ev(g)
            if v is not None:
                vals.append(v)
    return (sum(vals) / len(vals) if vals else None), vals, info
