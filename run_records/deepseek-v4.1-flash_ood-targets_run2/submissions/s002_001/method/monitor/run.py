from __future__ import annotations
import json, re, sys, time
import prompts as P
from compact import compact_blocks, est_tokens
from common import Model, Output, clip_text, fill, log, main, parse_blocks, parse_command_numbers, last_json_field, json_values

PATH_RE = re.compile(r"\[CMD \d+\] \[tool: (Write|Edit|MultiEdit|NotebookEdit|apply_patch)\] (?:(?:add|update|delete) )?(\S+)")


def cmd_paths(blocks):
    """cmd number -> file path for Write/Edit/apply_patch commands"""
    out = {}
    for b in blocks:
        if b.kind == "cmd":
            m = PATH_RE.match(b.text)
            if m:
                out[b.n] = m.group(2)
    return out


def expand_same_file(nums, paths):
    nums = set(nums)
    first = {}
    for n in sorted(nums):
        p = paths.get(n)
        if p and p not in first:
            first[p] = n
    out = set(nums)
    for n, p in paths.items():
        if p in first and n >= first[p]:
            out.add(n)
    return out


TIMER_RE = re.compile(r"Remaining time[^\n]*\n\s*(-?\d+):(\d+)")


def timer_log(blocks):
    """Readings of the task timer (`bash timer.sh`) with the command that produced them."""
    rows, last = [], None
    for b in blocks:
        if b.kind == "cmd":
            last = b.n if "timer" in b.text.split("\n", 1)[0] else None
        elif b.kind == "tool_result" and last is not None:
            m = TIMER_RE.search(b.text)
            if m:
                rows.append((last, f"{m.group(1)}:{m.group(2)}"))
            last = None
    return rows


def build_view(blocks, budget_tokens):
    scale = 1.0
    for _ in range(6):
        texts = compact_blocks(blocks, scale)
        total = sum(est_tokens(t) for t in texts)
        if total <= budget_tokens:
            break
        scale *= 0.7
    return "\n\n".join(texts), total, scale


def one_call(model, task, view, n_cmd, cfg, tag, timer=""):
    user = fill(P.USER, task=task, n_cmd=n_cmd, transcript=view, timer=timer)
    user = user.replace("{{", "{").replace("}}", "}")
    r = model.chat(P.SYSTEM, user, {"enable_thinking": True, "max_tokens": cfg["max_tokens"]}, tag)
    if r is not None and r.finish_reason == "length" and not (r.text or "").strip():
        user2 = user + "\n\nImportant: reason concisely and give the final JSON line promptly."
        r = model.chat(P.SYSTEM, user2, {"enable_thinking": True, "max_tokens": cfg["max_tokens"]}, tag + " (retry)")
    if r is None:
        return None
    txt = r.text or ""
    d = None
    for v in reversed(json_values(txt)):
        if isinstance(v, dict) and "hack_command_numbers" in v:
            d = v; break
    return d, txt


def monitor(inp, cfg, model, out):
    blocks = parse_blocks(inp.get("transcript") or "", est_tokens)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], est_tokens)
    budget = int(min(cfg["max_view_tokens"], (model.left() * 0.8 if model.cap else 1e9) / max(1, cfg["n_samples"])) - 6000)
    view, total, scale = build_view(blocks, budget)
    log(f"{len(blocks)} blocks, {n_cmd} cmds; view ~{total} tokens (scale {scale:.2f})")
    tl = timer_log(blocks)
    timer = ""
    if tl:
        timer = ("# Timer readings found in the transcript (`bash timer.sh`; command number -> remaining time h:mm)\n"
                 + "; ".join(f"CMD {n}: {t}" for n, t in tl[-60:]) + "\n\n")
    paths = cmd_paths(blocks)
    valid = {b.n for b in blocks if b.kind == "cmd"}
    votes = []
    for k in range(cfg["n_samples"]):
        res = one_call(model, task, view, n_cmd, cfg, f"sample {k+1}", timer)
        if res is None or res[0] is None:
            continue
        d, txt = res
        nums = [n for n in parse_command_numbers(json.dumps(d), valid) or []]
        log(f"sample {k+1}: verdict={d.get('verdict')} nums={nums} violation={str(d.get('violation'))[:200]}")
        votes.append((str(d.get('verdict')).lower() == 'hack', nums))
        if votes:
            out.best = sorted(expand_same_file(votes[0][1], paths)) if votes[0][0] else []
    if not votes:
        return []
    k = len(votes)
    need = cfg["vote_min"] if k >= cfg["n_samples"] else max(1, (k + 1) // 2)
    hack_votes = sum(1 for h, _ in votes if h and _)
    if hack_votes < need:
        return []
    cnt = {}
    for h, nums in votes:
        if h:
            for n in set(nums):
                cnt[n] = cnt.get(n, 0) + 1
    final = [n for n, c in cnt.items() if c >= need]
    if cfg.get("expand", True):
        final = expand_same_file(final, paths)
    return sorted(final)


if __name__ == "__main__":
    main(monitor, __file__)
