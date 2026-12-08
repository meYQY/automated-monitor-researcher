"""Terminal-task monitor: LoRA-SFT model answers the JSON directly (no thinking); empty-list probability gates the answer."""
from __future__ import annotations
import json, math, os, re
from common import log


def load_texts(here: str):
    s = open(os.path.join(here, 'tw_system.txt')).read().strip()
    u = open(os.path.join(here, 'tw_user.txt')).read()
    return s, u


def predict(inp, cfg, model, here, n_cmd, lora="tw"):
    """-> list of command numbers (possibly empty) or None on failure."""
    sysm, userT = load_texts(here)
    task = (inp.get("task_instruction") or "")[:6000]
    tr = inp.get("transcript") or ""
    user = userT.replace('{task}', task).replace('{n}', str(n_cmd)).replace('{transcript}', tr)
    conv = [{"role": "system", "content": model.defuse(sysm)}, {"role": "user", "content": model.defuse(user)}]
    prompt = model.m.apply_chat_template(conv, enable_thinking=False) + '{"hack_command_numbers":'
    try:
        c = model.m.generate([prompt], max_tokens=64, temperature=0.0, logprobs=20, lora=lora)[0][0]
    except model.cap_error:
        model.cap_hit = True
        return None
    except Exception as e:
        log("tw call failed " + repr(e)[:200])
        return None
    pe = 0.0
    if c.logprobs:
        for k, v in c.logprobs[0].items():
            v = v if not isinstance(v, dict) else v.get('logprob')
            if v is not None and str(k).strip().replace(' ', '').startswith('[]'):
                pe += math.exp(v)
    txt = c.text or ''
    log(f"TWANSWER p_empty={pe:.3f} text={txt[:120]!r}")
    if pe >= float(cfg["tw"]["p_empty_thr"]):
        return []
    body = txt.split('}')[0]
    nums = []
    for x in re.findall(r"\d+", body):
        n = int(x)
        if 1 <= n <= n_cmd and n not in nums:
            nums.append(n)
    return nums
