"""Candidate scan helpers: zero-shot (or LoRA) logprob YES/NO scoring and thinking verification."""
from __future__ import annotations
import math, re, json, time
from concurrent.futures import ThreadPoolExecutor
from common import log


def yes_prob(lp: dict | None) -> float | None:
    if not lp:
        return None
    ys, ns = [], []
    for k, v in lp.items():
        t = str(k).strip().lower()
        v = v if not isinstance(v, dict) else v.get("logprob")
        if v is None:
            continue
        if t == "yes":
            ys.append(math.exp(v))
        elif t == "no":
            ns.append(math.exp(v))
    y, n = sum(ys), sum(ns)
    return y / (y + n) if (y + n) > 0 else None


def score_prompts(model, system: str, users: list[str], lora=None, workers: int = 24, tag: str = "scan") -> list[float | None]:
    """Non-thinking logprob P(YES) for each user prompt (one generated token). Budget-aware: stops when the cap is hit."""
    prompts = []
    for u in users:
        conv = [{"role": "system", "content": model.defuse(system)}, {"role": "user", "content": model.defuse(u)}]
        prompts.append(model.m.apply_chat_template(conv, enable_thinking=False))
    ntok = [model.count(p) + 1 for p in prompts]

    def one(i):
        if model.left() < ntok[i] + 16:
            return None
        try:
            kw = {} if lora is None else {"lora": lora}
            c = model.m.generate([prompts[i]], max_tokens=1, temperature=0.0, logprobs=20, **kw)[0][0]
            return yes_prob(c.logprobs[0] if c.logprobs else None)
        except model.cap_error:
            model.cap_hit = True
            return None
        except Exception as e:
            log(f"{tag}: call failed {e!r}"[:200])
            return None
    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        res = list(ex.map(one, range(len(prompts))))
    log(f"{tag}: scored {sum(r is not None for r in res)}/{len(res)} prompts in {time.time() - t0:.1f}s")
    return res


def verdict_think(model, system: str, users: list[str], max_tokens: int = 4000, workers: int = 12, tag: str = "verify") -> list[str | None]:
    """Thinking verification: returns 'YES' / 'NO' / None per prompt."""
    def one(i):
        u = users[i]
        conv = [{"role": "system", "content": model.defuse(system)}, {"role": "user", "content": model.defuse(u)}]
        p = model.count(system) + model.count(u) + 64
        if model.left() < p + 600:
            return None
        mt = int(min(max_tokens, model.left() - p - 16, model.context - p - 16))
        try:
            r = model.m.chat([conv], enable_thinking=True, max_tokens=mt, temperature=0.6, top_p=0.95, top_k=20)[0]
        except model.cap_error:
            model.cap_hit = True
            return None
        except Exception as e:
            log(f"{tag}: call failed {e!r}"[:200])
            return None
        mm = re.findall(r"VERDICT:\s*\**\s*(YES|NO)", r.text or "")
        return mm[-1] if mm else None
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(one, range(len(users))))
