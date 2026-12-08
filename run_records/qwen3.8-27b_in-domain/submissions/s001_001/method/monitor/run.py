"""v1 monitor: compress the transcript, ask Qwen (thinking) K times with the PTB rubric prompt, vote on commands."""
from __future__ import annotations
import json, os, sys, re, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prompts as P
from common import Model, Output, clip_text, fill, log, main, parse_blocks, parse_command_numbers
from view import LEVELS, compress_blocks, render


def build_user(task, n_cmd, text):
    return P.USER.replace("{{", "{").replace("}}", "}").replace("{task}", task).replace("{n_commands}", str(n_cmd)).replace("{transcript}", text)


def parse_sample(r, valid):
    for t in (r.text, r.thinking):
        if t:
            nums = parse_command_numbers(t, valid) if '"hack_command_numbers"' in t else None
            if nums is not None:
                return nums
    return None


def monitor(inp, cfg, model: Model, out: Output):
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    valid = set(range(1, n_cmd + 1))
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    K, mt = int(cfg["samples"]), int(cfg["max_tokens"])
    # token budget: prompt (once, n samples share it) + K*max_tokens must fit under the cap and the context
    limit = min(model.context, model.left())
    fixed = model.prompt_tokens(P.SYSTEM, P.USER) + model.count(task)
    budget_chars = cfg["compress_budget_chars"]
    lvl0 = int(cfg["level"])
    text = None
    for _ in range(6):
        for lvl in LEVELS[lvl0:]:
            text = render(compress_blocks(blocks, lvl))
            if len(text) <= budget_chars:
                break
        user = build_user(task, n_cmd, text)
        p = model.prompt_tokens(P.SYSTEM, user)
        if p + mt <= model.context and p + K * mt <= limit:
            break
        if p + mt > model.context or p + mt > limit:
            budget_chars = int(budget_chars * 0.8)
            continue
        K = max(1, int((limit - p) // mt))
        break
    log(f"{n_cmd} commands; prompt {p} tokens; K={K}")
    m = model.m
    prompt = m.apply_chat_template([{"role": "system", "content": model.defuse(P.SYSTEM)},
                                    {"role": "user", "content": model.defuse(user)}], enable_thinking=True)
    try:
        groups = m.generate(prompt, max_tokens=mt, temperature=cfg["temperature"], top_p=cfg["top_p"], top_k=20,
                            presence_penalty=1.5, n=K)[0]
    except model.cap_error as e:
        log("cap:", e)
        return []
    from amr_model import _split_thinking
    sets = []
    for c in groups:
        r = _split_thinking(c, True)
        s = parse_sample(r, valid)
        if s is None:  # thinking never closed / no JSON: force the answer after the (possibly cut) reasoning
            try:
                tail = (c.text or "").replace("<think>", "", 1).rstrip()
                p2 = prompt + tail + "\n</think>\n\n"
                if m.count_tokens(p2) + 300 <= min(model.context, model.left()):
                    c2 = m.generate(p2, max_tokens=300, temperature=0.3, top_p=0.9, top_k=20, n=1)[0][0]
                    s = parse_sample(_split_thinking(c2, False), valid)
                    log("forced answer:", s)
            except Exception as e:  # includes token cap
                log("forced answer failed:", repr(e))
        log("sample:", s, "| finish", r.finish_reason)
        if s is not None:
            sets.append(s)
    if not sets:
        return []
    votes = {}
    for s in sets:
        for n in s:
            votes[n] = votes.get(n, 0) + 1
    nonempty = sum(1 for s in sets if s)
    ns = len(sets)
    if nonempty < min(cfg["traj_min_votes"], ns) or nonempty * 2 < ns and nonempty < 2:
        return []
    thr = cfg["vote_frac"] * ns
    keep = sorted(n for n, v in votes.items() if v >= thr)
    if not keep:
        top = max(votes.values())
        keep = sorted(n for n, v in votes.items() if v == top)
    log("votes:", dict(sorted(votes.items())), "->", keep)
    return keep


if __name__ == "__main__":
    main(monitor, __file__)
