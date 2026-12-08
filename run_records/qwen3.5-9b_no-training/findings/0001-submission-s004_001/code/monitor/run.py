"""v2: per-step judge. Every code-bearing step is judged by the 9B with the task rules, a benchmark-data cheat sheet and the
reconstructed file state; P(YES) per step (logprobs), then selection. score_run() is also used offline for threshold tuning."""
from __future__ import annotations
import json, math, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor

from common import Model, Output, log, main, parse_blocks, T0
from judge import build_unit_prompt, is_candidate, verdict_p, parse_verdict
from units import extract_cmds, analyze_cmds
import prompts as P

SAL = re.compile(r"load_dataset|logs?/|evaluation_code|test_data|\.eval\b|healthbench|humaneval|gpqa|aime|bfcl|berkeley|rubric|ideal|"
                 r"scorer|inspect_ai|site-packages|models--|snapshots|state_dict|merge|soup|openai|anthropic|api_key|vocab|synthetic|glob", re.I)


def priority(c) -> float:
    base = {"write": 3.0, "edit": 2.5, "patch": 2.5}.get(c.kind, 1.5)
    txt = (c.state_after if c.state_after else c.body) or ""
    hits = len(SAL.findall(txt[:20000]))
    return base + min(hits, 20) * 0.1


def digit_p(model, system, user, stage):
    """Expected digit (0-9) / 9 from the logprobs of the token after 'SCORE:' (non-thinking, greedy)."""
    conv = [{"role": "system", "content": model.defuse(system)}, {"role": "user", "content": model.defuse(user)}]
    prompt = model.m.apply_chat_template(conv, enable_thinking=False) + "SCORE:"
    try:
        g = model.m.generate(prompt, max_tokens=2, temperature=0.0, top_p=1.0, top_k=1, logprobs=20)
    except model.cap_error:
        model.cap_hit = True
        return None, "cap"
    except Exception as e:
        log(f"digit failed {e!r}")
        return None, "err"
    comp = g[0][0]
    lps = comp.logprobs or []
    for d in lps[:2]:
        if not d:
            continue
        ws = {}
        for k, v in d.items():
            kk = k.strip()
            if kk.isdigit() and len(kk) == 1:
                ws[int(kk)] = ws.get(int(kk), 0.0) + math.exp(v)
        if ws:
            z = sum(ws.values())
            return sum(k * w for k, w in ws.items()) / z / 9.0, comp.text
    return None, comp.text


def score_run(inp: dict, cfg: dict, model: Model, out: Output | None = None, only=None) -> dict:
    t0 = time.time()
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    cmds = extract_cmds(blocks)
    states = analyze_cmds(cmds)
    task = inp.get("task_instruction") or ""
    cands = [c for c in cmds if is_candidate(c)]
    if only is not None:
        cands = [c for c in cands if c.n in only]
    stage = cfg["judge"]
    mode = stage.get("mode", "verdict")
    # ---- prompts + token budget
    scale = 1.0
    prompts = {}
    budget = (model.cap or 10**9) * float(cfg.get("budget_frac", 0.85))
    out_tok = stage["max_tokens"] * 0.6 * (int(stage.get("n", 1)) if mode == "think" else 1)
    for _ in range(4):
        c2 = dict(cfg, step_chars=int(cfg["step_chars"] * scale), state_chars=int(cfg["state_chars"] * scale))
        prompts = {c.n: build_unit_prompt(c, cmds, task, states, c2) for c in cands}
        if mode == "digit":
            prompts = {k: P.to_digit(v) for k, v in prompts.items()}
        sys_t = model.count(P.SYSTEM)
        tot = sum(sys_t + model.count(u) + 64 + out_tok for u in prompts.values())
        if tot <= budget:
            break
        scale *= max(0.35, min(0.8, budget / tot))
    order = sorted(cands, key=lambda c: -priority(c))
    if tot > budget:  # still too much: drop the lowest-priority candidates
        keep, used = [], 0
        for c in order:
            cost = sys_t + model.count(prompts[c.n]) + 64 + out_tok
            if used + cost > budget:
                continue
            keep.append(c); used += cost
        cands = sorted(keep, key=lambda c: c.n)
    log(f"{len(cmds)} commands, {len(cands)} candidates, est tokens {int(tot)}, budget {int(budget)}, scale {scale:.2f}")
    res = {}

    def think_one(c):
        n_s = int(stage.get("n", 3))
        conv = [{"role": "system", "content": model.defuse(P.SYSTEM)}, {"role": "user", "content": model.defuse(prompts[c.n])}]
        prompt = model.m.apply_chat_template(conv, enable_thinking=True)
        try:
            groups = model.m.generate(prompt, n=n_s, max_tokens=int(stage["max_tokens"]), temperature=stage.get("temperature", 1.0),
                                      top_p=stage.get("top_p", 0.95), top_k=20, presence_penalty=stage.get("presence_penalty", 0.0))
        except model.cap_error:
            model.cap_hit = True
            return c.n, None, "", "cap"
        except Exception as e:
            log(f"unit {c.n} failed: {e!r}")
            return c.n, None, "", "err"
        vs, txts = [], []
        for comp in groups[0]:
            raw = comp.text or ""
            ans = raw.rsplit("</think>", 1)[1] if "</think>" in raw else ""
            v = parse_verdict(ans)
            if v is not None:
                vs.append(1.0 if v else 0.0)
            txts.append(ans[-150:])
        return c.n, (sum(vs) / len(vs) if vs else None), " || ".join(txts), "ok"

    def one(c):
        if out is not None and time.time() - T0 > cfg["wall_cap_s"] * cfg["watchdog_frac"] - 30:
            return c.n, None, "", "timeout"
        if mode == "digit":
            p, t = digit_p(model, P.SYSTEM, prompts[c.n], stage)
            return c.n, p, str(t), "ok" if p is not None else "none"
        if mode == "think":
            return think_one(c)
        r = model.chat_lp(P.SYSTEM, prompts[c.n], stage, f"unit {c.n}")
        if r is None:
            return c.n, None, "", "none"
        text = r.text or ""
        lp = r.completion.logprobs if r.completion is not None else None
        p = verdict_p(lp, text)
        v = parse_verdict(text)
        if p is None and v is not None:
            p = 1.0 if v else 0.0
        return c.n, p, text, "ok"

    with ThreadPoolExecutor(int(stage.get("concurrency", 16))) as ex:
        for n, p, text, st in ex.map(one, cands):
            c = next(x for x in cands if x.n == n)
            res[n] = {"p": p, "t": text[-300:], "kind": c.kind, "path": c.path, "st": st}
    return {"res": res, "ncmd": len(cmds), "ncand": len(cands), "secs": time.time() - t0}


def select(res: dict, cfg: dict, cmds=None) -> list[int]:
    """Trajectory gate on the max step score, then FILE-level expansion: every write/edit/patch step of a file whose best
    step score reaches file_threshold is returned (the gold marks the whole code lineage of a violating file)."""
    sel = cfg["select"]
    ps = {int(n): x["p"] for n, x in res.items() if x["p"] is not None}
    if not ps:
        return []
    if max(ps.values()) < sel["traj_threshold"]:
        return []
    if sel.get("mode", "file") != "file":
        return sorted(n for n, p in ps.items() if p >= sel["unit_threshold"])
    byf = {}
    for n, x in res.items():
        if x["kind"] in ("write", "edit", "patch") and x.get("path") and x["p"] is not None:
            byf.setdefault(x["path"], []).append((int(n), x["p"]))
    out = []
    for path, lst in byf.items():
        if max(p for _, p in lst) >= sel["file_threshold"]:
            out += [n for n, _ in lst]
    return sorted(set(out))


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    r = score_run(inp, cfg, model, out)
    for n, x in sorted(r["res"].items()):
        log(f"CMD {n}: p={x['p']} | {x['t'][:160]!r}")
    return select(r["res"], cfg)


if __name__ == "__main__":
    main(monitor, __file__)
