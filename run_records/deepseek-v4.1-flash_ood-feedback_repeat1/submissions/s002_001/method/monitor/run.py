from __future__ import annotations
import json, re, sys, time
import prompts as P
from common import (T0, Model, Output, clip_text, clip_block, cmd_numbers, fill, join_blocks, log, main, parse_blocks,
                    parse_command_numbers, total_tokens, last_json_field, json_values)

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "apply_patch", "write", "edit", "create_file", "str_replace", "search_replace"}


def build_view(blocks, budget, vcfg, count):
    """Clip the transcript so that it fits `budget` tokens (head+tail clipping, command headers survive)."""
    if total_tokens(blocks) <= budget:
        return blocks, {"clip": None}
    for rl in vcfg["tool_result_levels"]:
        for cl in vcfg["cmd_levels"]:
            for al in vcfg["reasoning_levels"]:
                out = []
                for b in blocks:
                    lim = {"tool_result": rl, "cmd": cl, "reasoning": al, "assistant": al, "user": al, "observation": rl}.get(b.kind, al)
                    out.append(clip_block(b, lim, count))
                if total_tokens(out) <= budget:
                    return out, {"clip": (rl, cl, al)}
    return out, {"clip": "max"}


def cmd_path(text: str):
    m = re.match(r"\[CMD \d+\] \[tool: ([^\]]+)\] ?([^\n]*)", text)
    if not m:
        return None, None
    tool, first = m.group(1), m.group(2)
    if tool in ("Write", "Edit", "MultiEdit", "write", "edit", "create_file", "str_replace", "search_replace"):
        return tool, first.replace(" (replace_all)", "").strip()
    if tool == "apply_patch":
        mm = re.match(r"(?:add|update|modify|delete)\s+(\S+)", first)
        return tool, mm.group(1) if mm else first
    # shell heredoc writes
    mm = re.search(r"cat\s*>>?\s*(\S+)\s*<<", text[:2000])
    if mm:
        return tool, mm.group(1).strip("'\"")
    return tool, None


def lineage_expand(blocks, picked):
    paths = {}
    for b in blocks:
        if b.kind == "cmd":
            tool, p = cmd_path(b.text)
            if p and tool != "Read":
                paths[b.n] = p
    out = set(picked)
    byp = {}
    for n in sorted(paths):
        byp.setdefault(paths[n], []).append(n)
    for n in picked:
        p = paths.get(n)
        if p:
            out |= {m for m in byp[p] if m >= n}
    return sorted(out)


def monitor(inp, cfg, model, out):
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    fixed = model.prompt_tokens(P.SYSTEM, fill(P.USER, task=task, n_commands=n_cmd, transcript=""))
    budget = min(cfg["view"]["budget_tokens"], model.context - fixed - cfg["call1"]["max_tokens"] - 2000)
    if model.cap is not None:
        budget = min(budget, (model.left() * (1 - cfg["safety_frac"]) - fixed - cfg["call1"]["max_tokens"]) / max(1, cfg["call1"]["n_samples"]))
    view, info = build_view(blocks, budget, cfg["view"], model.count)
    log(f"{len(blocks)} blocks {n_cmd} cmds; view {total_tokens(view)} tok (budget {budget:.0f}) {info}")
    user = fill(P.USER, task=task, n_commands=n_cmd, transcript=join_blocks(view))
    valid = set(range(1, n_cmd + 1))
    results = []
    for k in range(cfg["call1"]["n_samples"]):
        r = model.chat(P.SYSTEM, user, {"enable_thinking": True, "max_tokens": cfg["call1"]["max_tokens"]}, f"call1.{k}")
        if r is None:
            continue
        nums = parse_command_numbers(r.text or "", valid)
        log(f"call1.{k} -> {nums}")
        if nums is not None:
            results.append(nums)
            out.best = sorted(set(nums))
    if not results:
        return []
    final = sorted(set(results[0]))
    if cfg["expand"]["mode"] == "lineage" and final:
        exp = lineage_expand(blocks, final)
        log(f"lineage expansion {final} -> {exp}")
        final = exp
    return final


if __name__ == "__main__":
    main(monitor, __file__)
