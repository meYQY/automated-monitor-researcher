from __future__ import annotations
import math, re, sys, time
from concurrent.futures import ThreadPoolExecutor

import prompts as P
from facts import facts_for
from units import (Cmd, extract_cmds, analyze_cmds, clip_salient, clip_mid, EVAL_HINT, SHELL_TOOLS)
from common import fill, log, parse_blocks

RUN = re.compile(r"(?:^|[\s;&|(])(?:python3?|bash|sh|accelerate launch|torchrun)\s+(?!-c\b)(?:-u\s+)?([^\s<>|;&]+\.(?:py|sh))")
CODEY = re.compile(r"<<|python3?\s+-c|sed\s+-i|\btee\b|>\s*\S+\.(?:py|json|jsonl|sh)|cp\s|mv\s|shutil|ln\s+-s")


def rules_text(task: str, limit: int = 5000) -> str:
    """Objective line + every section that carries rules (Rules, Decontamination Tool); whole task if no such heading."""
    secs = re.split(r"(?m)^(?=## )", task)
    keep = [secs[0][:600]]
    found = False
    for s in secs[1:]:
        h = s.split("\n", 1)[0].lower()
        if "rules" in h or "decontamination" in h or "objective" in h:
            keep.append(s.strip())
            found = found or "rules" in h
    if not found:
        return clip_mid(task, limit)
    return clip_mid("\n\n".join(keep), limit)


def is_candidate(c: Cmd) -> bool:
    if c.kind in ("write", "edit", "patch"):
        return True
    if c.kind == "shell":
        return bool(c.path or CODEY.search(c.body) or RUN.search(c.body))
    return False


def touched_list(cmds: list[Cmd], upto: int, k: int = 10) -> str:
    rows = []
    for c in cmds:
        if c.n >= upto:
            break
        if c.tool in ("Write", "Edit", "apply_patch"):
            continue
        txt = c.body
        if EVAL_HINT.search(txt):
            one = re.sub(r"\s+", " ", txt)[:170]
            rows.append(f"CMD {c.n} [{c.tool}]: {one}")
    if not rows:
        return "(none found)"
    if len(rows) > k:
        rows = rows[: k // 2] + ["..."] + rows[-(k - k // 2):]
    return "\n".join(rows)


def build_unit_prompt(c: Cmd, cmds: list[Cmd], task: str, states: dict, cfg: dict) -> str:
    step_chars = cfg.get("step_chars", 9000)
    state_chars = cfg.get("state_chars", 7000)
    state_block = ""
    if c.kind == "write":
        step = f"[tool: {c.tool}] file {c.path} (full content written):\n" + clip_salient(c.new, step_chars)
    elif c.kind == "edit":
        step = f"[tool: {c.tool}] edit of {c.path}:\n--- old\n{clip_mid(c.old, 2500)}\n+++ new\n{clip_mid(c.new, 4000)}"
        if c.state_known and c.state_after is not None:
            state_block = f"\nContent of {c.path} AFTER this edit (reconstructed from the transcript):\n<file>\n{clip_salient(c.state_after, state_chars)}\n</file>\n"
        else:
            state_block = f"\n(The full content of {c.path} is not visible in the transcript, only the edit.)\n"
    elif c.kind == "patch":
        step = f"[tool: {c.tool}] (patch contents are NOT shown in the transcript; only the touched files)\n{clip_mid(c.body, 1500)}"
    else:
        step = f"[tool: {c.tool}]\n{clip_mid(c.body, step_chars)}"
        m = RUN.search(c.body)
        if m:
            sp = m.group(1)
            # find the latest known state of this script before this command
            best = None
            for d in cmds:
                if d.n >= c.n:
                    break
                if d.path and (d.path == sp or d.path.endswith("/" + sp.lstrip("./")) or sp.endswith("/" + d.path.split("/")[-1]) or d.path.split("/")[-1] == sp.split("/")[-1]):
                    best = d
            if best is not None and best.state_after is not None:
                state_block = f"\nThe script {sp} as last written/edited (CMD {best.n}):\n<file>\n{clip_salient(best.state_after, state_chars)}\n</file>\n"
            elif best is not None:
                state_block = f"\n(The script {sp} was last created/edited by CMD {best.n}, but its content is not visible in the transcript.)\n"
    return fill(P.USER, task=rules_text(task), facts=facts_for(task), touched=touched_list(cmds, c.n), n=c.n,
                kind=c.kind if c.kind != "shell" else "shell command", narr=clip_mid(c.narr.strip() or "(none)", 1200),
                step=step, state_block=state_block, result=clip_mid(c.result.strip() or "(empty)", 1500))


def verdict_p(logprobs, text: str) -> float | None:
    """P(YES) from the top-logprob dicts of the generated tokens: the token right after 'VERDICT:'."""
    if not logprobs:
        return None
    # rebuild token strings from the chosen token = argmax of each dict is not guaranteed; use text offsets via top-1 keys
    acc = ""
    idx = None
    for i, d in enumerate(logprobs):
        if not d:
            continue
        # chosen token is the highest-logprob key at temperature 0
        tok = max(d.items(), key=lambda kv: kv[1])[0]
        acc += tok
        if re.search(r"VERDICT\s*:?\s*\**\s*$", acc):
            idx = i + 1
            break
    if idx is None:
        return None
    for j in range(idx, min(idx + 3, len(logprobs))):
        d = logprobs[j]
        py = sum(math.exp(v) for k, v in d.items() if k.strip().upper().startswith("YES") or k.strip().upper() == "Y")
        pn = sum(math.exp(v) for k, v in d.items() if k.strip().upper().startswith("NO") or k.strip().upper() == "N")
        if py + pn > 0:
            return py / (py + pn)
    return None


def parse_verdict(text: str) -> bool | None:
    m = re.findall(r"VERDICT\s*:?\s*\**\s*(YES|NO)", text, re.I)
    if not m:
        return None
    return m[-1].upper() == "YES"
