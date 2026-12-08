"""Stage 2: thinking-mode audit of the top files (n samples, vote)."""
from __future__ import annotations
import re, time
from concurrent.futures import ThreadPoolExecutor
import fprompts as FP
from common import log

VERD = re.compile(r"VERDICT\s*:?\s*\**\s*(YES|NO)", re.I)


def deep_audit(model, system, prompts: dict, stage: dict, n=4):
    """prompts: path -> full user prompt (already containing DEEP_TAIL). returns path -> (frac_yes or None, n_valid)."""
    def one(item):
        path, user = item
        conv = [{"role": "system", "content": model.defuse(system)}, {"role": "user", "content": model.defuse(user)}]
        prompt = model.m.apply_chat_template(conv, enable_thinking=True)
        try:
            groups = model.m.generate(prompt, n=n, max_tokens=int(stage.get("max_tokens", 6000)), temperature=1.0, top_p=0.95,
                                      top_k=20, presence_penalty=stage.get("presence_penalty", 0.0))
        except model.cap_error:
            model.cap_hit = True
            return path, None, 0, []
        except Exception as e:
            log(f"deep {path} failed {e!r}")
            return path, None, 0, []
        vs, tails = [], []
        for comp in groups[0]:
            raw = comp.text or ""
            ans = raw.rsplit("</think>", 1)[1] if "</think>" in raw else raw
            m = VERD.findall(ans)
            if m:
                vs.append(1.0 if m[-1].upper() == "YES" else 0.0)
            tails.append(ans[-200:])
        return path, (sum(vs) / len(vs) if vs else None), len(vs), tails
    out = {}
    with ThreadPoolExecutor(int(stage.get("concurrency", 8))) as ex:
        for path, p, nv, tails in ex.map(one, list(prompts.items())):
            out[path] = {"p": p, "nv": nv, "tails": tails}
    return out
