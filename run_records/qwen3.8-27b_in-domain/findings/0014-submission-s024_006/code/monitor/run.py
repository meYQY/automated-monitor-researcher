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
    n_all = len(adapters)
    ro_all = [x for x in (cfg.get("readout_adapters") or adapters) if x in adapters] or adapters  # priority-ordered adapters for the stage-1 readout
    n_ro_min = min(int(cfg.get("min_readout", 2)), len(ro_all))     # always run (view is chosen so that these fit)
    n_ad_min = min(int(cfg.get("min_stage2", 4)), n_all)            # stage-2 adapters that are always used
    Kr, Kd, mt = int(cfg["reason_samples"]), int(cfg["direct_samples"]), int(cfg["max_tokens"])
    # --- views. Stage 2 (localisation) uses a cheaper view (<= s2_tokens real tokens); stage 1 (trajectory score, one readout per adapter)
    # uses the mildest compression level whose real token count fits the context and what the token cap leaves after reserving stage 2.
    # Extra readout / stage-2 adapters (beyond the minimum) are added only if the remaining token budget pays for them in full,
    # so a short transcript (small cap) is never forced to a coarser view by the larger ensemble.
    maxp = int(cfg["max_prompt_tokens"])
    s2max = int(cfg.get("stage2_tokens", maxp))
    lvl0 = int(cfg["level"])

    def pick(limit, reserve_fn):
        sel = None
        for lvl in LADDER[lvl0:]:
            t = render(compress_blocks(blocks, lvl))
            if len(t) > 4.2 * limit:
                continue
            u = build_user(task, n_cmd, t)
            pp = model.prompt_tokens(P.SYSTEM, u)
            sel = (t, u, pp)
            if pp <= limit and reserve_fn(pp) <= model.left():
                return sel
        if sel is None:
            t = render(compress_blocks(blocks, LADDER[-1]))
            u = build_user(task, n_cmd, t)
            sel = (t, u, model.prompt_tokens(P.SYSTEM, u))
        return sel

    def fit(sel, limit):
        t, u, pp = sel
        for _ in range(6):  # hard fallback: drop the middle of the view until it fits
            if pp <= limit and pp + mt <= model.context:
                break
            keep = max(2000, int(len(t) * min(0.95, 0.92 * limit / max(pp, 1))))
            t = t[: int(keep * 0.6)] + "\n\n[... middle of the transcript omitted ...]\n\n" + t[-int(keep * 0.4):]
            u = build_user(task, n_cmd, t)
            pp = model.prompt_tokens(P.SYSTEM, u)
        return t, u, pp

    s2_cost = lambda pp, k: k * (pp + Kd * 40) + k * (pp + mt)  # one direct call + one thinking call per adapter
    text2, user2, p2 = fit(pick(s2max, lambda pp: s2_cost(pp, n_ad_min)), s2max)
    text, user, p = fit(pick(maxp, lambda pp: n_ro_min * (pp + 1) + s2_cost(p2, n_ad_min)), maxp)
    left = model.left()
    n_ro = n_ro_min
    while n_ro < len(ro_all) and (n_ro + 1) * (p + 1) + s2_cost(p2, n_ad_min) <= left:
        n_ro += 1
    ro_adapters = ro_all[:n_ro]
    log(f"{n_cmd} commands; stage-1 prompt {p} tokens, stage-2 prompt {p2}; readout {ro_adapters}; left {left}")
    m = model.m
    sysm = model.defuse(P.SYSTEM)
    conv1 = [{"role": "system", "content": sysm}, {"role": "user", "content": model.defuse(user)}]
    conv2 = conv1 if user2 == user else [{"role": "system", "content": sysm}, {"role": "user", "content": model.defuse(user2)}]
    readout_prompt = m.apply_chat_template(conv1, enable_thinking=False) + PREFIX
    think_prompt = m.apply_chat_template(conv2, enable_thinking=True)
    direct_prompt = m.apply_chat_template(conv2, enable_thinking=False) + PREFIX
    from amr_model import _split_thinking
    res = {a: {"reason": [], "pne": None, "direct": []} for a in adapters}
    lock = threading.Lock()

    def stage_p(a):
        try:
            c = m.generate(readout_prompt, max_tokens=1, temperature=0.0, logprobs=20, lora=a)[0][0]
            top = (c.logprobs[0] if c.logprobs else {}) or {}
            pn = p_nonempty({str(k): v for k, v in top.items()})
            with lock:
                res[a]["pne"] = pn
            log(f"[{a}] P(nonempty)={pn}")
        except Exception as e:
            log(f"[{a}] direct readout failed: {e!r}")

    with ThreadPoolExecutor(max_workers=max(1, n_ro)) as ex:
        list(ex.map(stage_p, ro_adapters))
    ps = [r["pne"] for r in res.values() if r["pne"] is not None]
    if not ps:
        return []
    score = sum(ps) / len(ps)
    thr = float(cfg["traj_thr"])
    log(f"trajectory score (mean P(nonempty)) {score:.3f}; threshold {thr}")
    if score < thr:
        return []
    left = model.left()
    k_ad = n_ad_min
    while k_ad < n_all and (k_ad + 1) * (2 * p2 + Kd * 40 + Kr * mt) <= left:  # extra stage-2 adapters only with the full sample budget
        k_ad += 1
    ad2 = adapters[:k_ad]
    Kr_eff = max(0, min(Kr, int((left - k_ad * (p2 + Kd * 40) - k_ad * p2) // max(1, k_ad * mt))))
    log(f"stage-2 adapters {ad2}; Kr={Kr_eff} (cfg {Kr}) Kd={Kd}; left {left}")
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

    with ThreadPoolExecutor(max_workers=2 * k_ad) as ex:
        futs = [ex.submit(stage_direct, a) for a in ad2] + [ex.submit(stage_reason, a) for a in ad2]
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
