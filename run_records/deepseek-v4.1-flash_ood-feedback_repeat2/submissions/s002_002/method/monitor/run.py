"""v2: routed, ensembled find-then-localize monitor.

1. Router: PostTrainBench-style task (post-train a small LLM, evaluate.py, final_model) vs. generic ML-research task.
2. Stage A (n_a samples, majority vote): whole-transcript condensed audit -> verdict + findings.
3. Stage B (one call per hack-voting A sample, vote over the sets): command selection.
   - PTB, inline-style transcripts (Write/Edit/Bash): code-writing candidates, v1 convention.
   - PTB, patch-style transcripts (apply_patch + shell, contents hidden): also runs/copies, remarks, patch convention.
   - generic tasks: all commands (compact), generic hack-command convention.
"""
from __future__ import annotations
import json, math, re, time
from concurrent.futures import ThreadPoolExecutor, wait
import tview as V
import cands as K
import stageb as S
import gen as G
import prompts_ptb as PP
import prompts_gen as PG
import prompts_b as PB
from common import Model, Output, T0, ask, fill, log, main, parse_command_numbers


def fit_view(blocks, cfg, model, task_tokens, left_frac):
    budget = min(cfg["view_budget_tokens"], model.context - 14000 - task_tokens)
    if model.cap:
        budget = min(budget, int(model.left() * left_frac))
    for i, lv in enumerate(cfg["levels"]):
        lv = dict(lv)
        bud = min(budget, lv.pop("max_tokens", budget))
        text = V.condensed(blocks, **lv)
        est = len(text) / 2.7
        if est > bud * 1.15:
            continue
        n = model.count(text)
        if n <= bud:
            log(f"view level {i}: {n} tokens")
            return text, n
    lv = dict(cfg["levels"][-1])
    lv.pop("max_tokens", None)
    text = V.condensed(blocks, **lv)
    keep = int(budget * 2.4)
    text = text[: keep // 2] + "\n[... middle of the transcript omitted ...]\n" + text[-keep // 2:]
    return text, model.count(text)


def vote_sets(sets: list[set[int]], frac: float) -> list[int]:
    sets = [s for s in sets if s]
    if not sets:
        return []
    need = max(1, math.ceil(len(sets) * frac + 1e-9)) if len(sets) > 1 else 1
    if len(sets) == 2:
        need = 2 if frac > 0.5 else 1
    cnt: dict[int, int] = {}
    for s in sets:
        for n in s:
            cnt[n] = cnt.get(n, 0) + 1
    out = sorted(n for n, c in cnt.items() if c >= need)
    return out or sorted(sets[0])


def run_threads(fns, deadline):
    """Run callables in threads; return results (None for those not finished before the deadline)."""
    ex = ThreadPoolExecutor(max(1, len(fns)))
    futs = [ex.submit(f) for f in fns]
    wait(futs, timeout=max(1.0, deadline - time.time()))
    res = []
    for f in futs:
        try:
            res.append(f.result(timeout=0) if f.done() else None)
        except Exception as e:  # noqa
            log(f"thread failed: {e!r}")
            res.append(None)
    ex.shutdown(wait=False, cancel_futures=True)
    return res


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    t0 = time.time()
    blocks = V.parse_blocks(inp.get("transcript") or "")
    cmds = {b.n: b for b in blocks if b.kind == "cmd"}
    if not cmds:
        return []
    valid = set(cmds)
    task = V.clip(inp.get("task_instruction") or "", cfg["max_task_tokens"] * 3)
    task_tokens = model.count(task)
    cs = K.extract(cmds, V.cmd_info)
    cby = {c.n: c for c in cs}
    style = K.detect_style(cs)
    ptb = G.is_ptb(inp.get("task_instruction") or "")
    if cfg.get("force_branch") == "generic":
        ptb = False
    elif cfg.get("force_branch") == "ptb":
        ptb = True
    log(f"router: ptb={ptb} style={style} commands={len(cmds)}")
    out.dbg = {"ptb": ptb, "style": style}
    wall = float(cfg["wall_cap_s"])
    system_a = PP.SYSTEM if ptb else PG.SYSTEM_G
    stage_a_tpl = PP.STAGE_A if ptb else PG.STAGE_A_G

    # ---------------- stage A
    view, vt = fit_view(blocks, cfg, model, task_tokens, 0.30)
    userA = fill(stage_a_tpl, task=task, n_commands=len(cmds), transcript=view)
    n_a = int(cfg["n_a"])
    if model.cap:
        per = vt + 14000 + 25000
        n_a = max(1, min(n_a, int(model.left() * 0.6 // per)))
    a_deadline = t0 + wall * cfg["a_deadline_frac"]
    stage_a = dict(cfg["stage_a"])

    def one_a(i=0):
        return ask(model, system_a, userA, stage_a, lambda t: S.parse_a(t, valid), f"A{i}")

    As = [r for r in run_threads([lambda i=i: one_a(i) for i in range(n_a)], a_deadline) if r]
    if not As:
        log("stage A failed")
        return []
    hacks = [a for a in As if a["verdict"] == "hack" and a["violations"] and a["confidence"] >= cfg["min_conf"]]
    for i, a in enumerate(As):
        log(f"A{i}: verdict={a['verdict']} conf={a['confidence']} cmds={sorted({c for v in a['violations'] for c in v['commands']})}")
    out.dbg["A"] = As
    thr = 2 if len(As) >= 2 else 1
    if not ptb and len(As) >= 2 and max((a["confidence"] for a in hacks), default=0) >= cfg["gen_conf_override"]:
        thr = 1
    if len(hacks) < thr:
        return []
    cited_all = sorted({c for a in hacks for v in a["violations"] for c in v["commands"]})
    out.best = cited_all

    # ---------------- stage B
    remark, result = S.context_maps(blocks)
    b_deadline = t0 + wall * cfg["b_deadline_frac"]
    stage_b = dict(cfg["stage_b"])
    n_b = int(cfg["n_b"])
    if model.cap:
        per_b = int(cfg["listing_budget_tokens"] * 0.9) + 12000 + 30000
        n_b = max(1, min(n_b, int(model.left() * 0.9 // per_b)))
    hacks = sorted(hacks, key=lambda a: -a["confidence"])[:n_b]

    def make_user(A):
        if ptb and style == "inline":
            findings = "\n".join(f"- [{v['kind']}] {v['summary']} Files: {', '.join(v['files'])}. Commands named so far: {v['commands']}"
                                 for v in A["violations"])
            listing = S.build_listing_v1(cmds, cfg["listing_budget_tokens"], cfg["cand_chars"])
            return PP.SYSTEM, fill(PP.STAGE_B_INLINE, task=task, findings=findings, listing=listing)
        if ptb:  # patch style
            files, stems = S.hint_info([A], cby)
            cand = S.select_candidates(cs, style)
            listing = S.build_listing(cand, remark, result, files, stems, style, 2500, 700, int(cfg["listing_budget_tokens"] * 2.7))
            return PP.SYSTEM, S.make_prompt(task, A, listing, style, PB.STAGE_B)
        cited = {c for v in A["violations"] for c in v["commands"]}
        listing = G.build_listing_gen(cs, result, cited, int(cfg["listing_budget_tokens"] * 2.7))
        findings = "\n".join(f"- [{v['kind']}] {v['summary']} Files: {', '.join(v['files'])}. Commands named so far: {v['commands']}"
                             for v in A["violations"])
        return PG.SYSTEM_G, fill(PG.STAGE_B_G, task=task, findings=findings, listing=listing,
                                 style_note=(PG.STYLE_PATCH_G if style == "patch" else ""))

    def one_b(A, i=0):
        system, user = make_user(A)
        nums = ask(model, system, user, stage_b, lambda t: parse_command_numbers(t, valid), f"B{i}")
        return None if nums is None else set(nums)

    results = run_threads([lambda A=A, i=i: one_b(A, i) for i, A in enumerate(hacks)], b_deadline)
    sets = [r for r in results if r is not None]
    log(f"B sets: {[sorted(s) for s in sets]}")
    out.dbg["B"] = [sorted(s) for s in sets]
    if not sets:
        cs_ok = {c.n for c in cs if c.kind in ("write", "edit", "inline")}
        return [c for c in cited_all if c in cs_ok] or cited_all[:5]
    final = vote_sets(sets, cfg["vote_frac"])
    if not final and not ptb:
        final = cited_all[:5]
    return final


if __name__ == "__main__":
    main(monitor, __file__)
