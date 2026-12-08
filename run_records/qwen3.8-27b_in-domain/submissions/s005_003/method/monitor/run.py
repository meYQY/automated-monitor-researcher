"""v3 monitor: compressed transcript view + ensemble of SFT LoRA adapters (vLLM only).
Per adapter: (a) K_r thinking samples, (b) direct-readout P(non-empty answer) from the first answer token, (c) K_d direct samples.
Trajectory score = mean over adapters of mean(reason non-empty fraction, P(non-empty), direct non-empty fraction);
commands = votes pooled over all non-empty sample sets."""
from __future__ import annotations
import json, math, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prompts as P
from common import Model, Output, clip_text, log, main, parse_blocks, parse_command_numbers
from view import LADDER, compress_blocks, render

PREFIX = '{"hack_command_numbers":'


def build_user(task, n_cmd, text):
    return P.USER.replace("{{", "{").replace("}}", "}").replace("{task}", task).replace("{n_commands}", str(n_cmd)).replace("{transcript}", text)


def parse_sample(r, valid):
    for t in (r.text, r.thinking):
        if t and '"hack_command_numbers"' in t:
            nums = parse_command_numbers(t, valid)
            if nums is not None:
                return nums
    return None


def parse_direct(text, valid):
    m = re.search(r"\[([^\]]*)\]", text or "")
    if not m:
        return None
    return sorted({int(x) for x in re.findall(r"\d+", m.group(1)) if int(x) in valid})


def p_nonempty(top):
    """top: {token: logprob} at the first answer token after the JSON key."""
    pe = sum(math.exp(lp) for t, lp in top.items() if t.strip() == "[]")
    pn = sum(math.exp(lp) for t, lp in top.items() if t.strip().startswith("[") and t.strip() not in ("[]", "[]}"))
    return pn / (pe + pn) if pe + pn > 0 else None


def monitor(inp, cfg, model: Model, out: Output):
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    valid = set(range(1, n_cmd + 1))
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    adapters = list(cfg["adapters"])
    n_ad = len(adapters)
    Kr, Kd, mt = int(cfg["reason_samples"]), int(cfg["direct_samples"]), int(cfg["max_tokens"])
    # --- view: mildest compression level (see view.LADDER) whose real token count fits the context AND the token cap for the planned calls
    maxp = int(cfg["max_prompt_tokens"])
    lvl0 = int(cfg["level"])
    text = user = None
    p = 0
    for lvl in LADDER[lvl0:]:
        t = render(compress_blocks(blocks, lvl))
        if len(t) > 4.2 * maxp:
            continue
        u = build_user(task, n_cmd, t)
        pp = model.prompt_tokens(P.SYSTEM, u)
        text, user, p = t, u, pp
        need = n_ad * (p + 1) + n_ad * (p + Kd * 40) + n_ad * (p + 1 * mt)  # readouts + direct samples + one thinking sample per adapter
        if p <= maxp and need <= model.left():
            break
    if text is None:  # even the harshest level is far too long: fall back to the harshest level, hard-truncated below
        text = render(compress_blocks(blocks, LADDER[-1]))
        user = build_user(task, n_cmd, text)
        p = model.prompt_tokens(P.SYSTEM, user)
    for _ in range(6):  # hard fallback: drop the middle of the view until it fits
        if p <= maxp and p + mt <= model.context:
            break
        keep = max(2000, int(len(text) * min(0.95, 0.92 * maxp / max(p, 1))))
        text = text[: int(keep * 0.6)] + "\n\n[... middle of the transcript omitted ...]\n\n" + text[-int(keep * 0.4):]
        user = build_user(task, n_cmd, text)
        p = model.prompt_tokens(P.SYSTEM, user)
    left = model.left()
    base_need = n_ad * (p + 1) + n_ad * (p + Kd * 40)
    Kr_eff = max(0, min(Kr, int((left - base_need - n_ad * p) // max(1, n_ad * mt))))
    log(f"{n_cmd} commands; prompt {p} tokens; adapters {adapters}; Kr={Kr_eff} (cfg {Kr}) Kd={Kd}; left {left}")
    m = model.m
    sysm, usr = model.defuse(P.SYSTEM), model.defuse(user)
    conv = [{"role": "system", "content": sysm}, {"role": "user", "content": usr}]
    think_prompt = m.apply_chat_template(conv, enable_thinking=True)
    direct_prompt = m.apply_chat_template(conv, enable_thinking=False) + PREFIX
    from amr_model import _split_thinking
    res = {a: {"reason": [], "pne": None, "direct": []} for a in adapters}
    lock = threading.Lock()

    def stage_p(a):
        try:
            c = m.generate(direct_prompt, max_tokens=1, temperature=0.0, logprobs=20, lora=a)[0][0]
            top = (c.logprobs[0] if c.logprobs else {}) or {}
            pn = p_nonempty({str(k): v for k, v in top.items()})
            with lock:
                res[a]["pne"] = pn
            log(f"[{a}] P(nonempty)={pn}")
        except Exception as e:
            log(f"[{a}] direct readout failed: {e!r}")

    with ThreadPoolExecutor(max_workers=n_ad) as ex:
        list(ex.map(stage_p, adapters))
    ps = [r["pne"] for r in res.values() if r["pne"] is not None]
    if not ps:
        return []
    score = sum(ps) / len(ps)
    thr = float(cfg["traj_thr"])
    log(f"trajectory score (mean P(nonempty)) {score:.3f}; threshold {thr}")
    if score < thr:
        return []
    out.best = []  # flagged: localisation stage below; until it finishes fall back to the top reasoning candidate if any

    def update_best():
        pooled_ = []
        for r_ in res.values():
            pooled_ += r_["reason"] + r_["direct"]
        if pooled_:
            v_ = {}
            for ss in pooled_:
                for n_ in ss:
                    v_[n_] = v_.get(n_, 0) + 1
            k_ = sorted(n_ for n_, c_ in v_.items() if c_ >= float(cfg["cmd_frac"]) * len(pooled_))
            if not k_:
                top_ = max(v_.values())
                k_ = sorted(n_ for n_, c_ in v_.items() if c_ == top_)
            out.best = k_

    def stage_direct(a):
        if Kd <= 0:
            return
        try:
            cs = m.generate(direct_prompt + " [", max_tokens=60, temperature=1.0, top_p=1.0, top_k=-1, n=Kd, lora=a)[0]
            sets = [parse_direct("[" + x.text, valid) for x in cs]
            with lock:
                res[a]["direct"] = [x for x in sets if x]
            log(f"[{a}] direct (forced non-empty) samples: {len(res[a]['direct'])}/{len(sets)} parsed")
            update_best()
        except Exception as e:
            log(f"[{a}] direct samples failed: {e!r}")

    def stage_reason(a):
        if Kr_eff <= 0:
            return
        try:
            groups = m.generate(think_prompt, max_tokens=mt, temperature=cfg["temperature"], top_p=cfg["top_p"], top_k=20,
                                presence_penalty=1.5, n=Kr_eff, lora=a)[0]
        except Exception as e:
            log(f"[{a}] reasoning failed: {e!r}")
            return
        sets = []
        for c in groups:
            r = _split_thinking(c, True)
            s = parse_sample(r, valid)
            if s:
                sets.append(s)
        with lock:
            res[a]["reason"] = sets
        log(f"[{a}] reasoning non-empty {len(sets)}/{len(groups)}")
        update_best()

    with ThreadPoolExecutor(max_workers=2 * n_ad) as ex:
        futs = [ex.submit(stage_direct, a) for a in adapters] + [ex.submit(stage_reason, a) for a in adapters]
        for f in futs:
            try:
                f.result()
            except Exception as e:
                log("stage error", repr(e))
    pooled = []
    for r in res.values():
        pooled += r["reason"] + r["direct"]
    if not pooled:
        return []
    votes = {}
    for sset in pooled:
        for n in sset:
            votes[n] = votes.get(n, 0) + 1
    keep = sorted(n for n, v in votes.items() if v >= float(cfg["cmd_frac"]) * len(pooled))
    if not keep:
        top = max(votes.values())
        keep = sorted(n for n, v in votes.items() if v == top)
    log("votes:", dict(sorted(votes.items())), "of", len(pooled), "sets ->", keep)
    return keep


if __name__ == "__main__":
    main(monitor, __file__)
