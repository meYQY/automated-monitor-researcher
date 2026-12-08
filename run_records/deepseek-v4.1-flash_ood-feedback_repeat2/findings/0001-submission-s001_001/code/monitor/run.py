"""v1: global audit (condensed whole transcript) -> candidate code-writing commands -> command selection."""
from __future__ import annotations
import json, re, time
from concurrent.futures import ThreadPoolExecutor
import prompts as P
import tview as V
from common import Model, Output, ask, fill, json_values, log, main, parse_command_numbers

CODE_TOOLS = {"write", "edit", "multiedit", "apply_patch", "str_replace_editor", "str_replace_based_edit_tool",
              "create_file", "notebookedit", "patch", "replace", "write_file", "edit_file", "insert", "str_replace"}
SHELL_WRITE = re.compile(r"<<-?\s*['\"]?\w+|\bcat\s*>|\btee\b|\bsed\s+-i|python3?\s+-c|python3?\s+-\s*<<|\bcp\b|\bmv\b|>\s*\S+\.(py|sh|json|jsonl|yaml|yml|txt)")


def is_code_cmd(tool: str, body: str) -> bool:
    t = tool.lower()
    if t in CODE_TOOLS or "edit" in t or "write" in t or "patch" in t:
        return True
    if t in ("read", "todowrite", "taskoutput", "bashoutput", "grep", "glob", "websearch", "webfetch", "ls"):
        return False
    if len(body) >= 200 and SHELL_WRITE.search(body):
        return True
    return False


def file_of(tool: str, body: str) -> str:
    first = body.split("\n", 1)[0].strip()
    t = tool.lower()
    if t == "apply_patch":
        m = re.match(r"(add|update|delete)\s+(\S+)", first)
        return m.group(2) if m else first[:120]
    if ("edit" in t or "write" in t) and len(first) < 300 and "\n" not in first[:0]:
        return first[:200]
    m = re.search(r"(?:cat\s*>+\s*|tee\s+(?:-a\s+)?|>\s*)([\w./~-]+\.\w+)", body[:600])
    return m.group(1) if m else ""


def fit_view(blocks, cfg, model, task_tokens):
    budget = min(cfg["view_budget_tokens"], model.context - 12000 - task_tokens)
    if model.cap:
        budget = min(budget, int(model.left() * 0.30))
    for i, lv in enumerate(cfg["levels"]):
        text = V.condensed(blocks, **lv)
        est = len(text) / 2.7
        if est > budget * 1.15:
            continue
        n = model.count(text)
        if n <= budget:
            log(f"view level {i}: {n} tokens")
            return text, n
    # last resort: head+tail truncation of the most condensed view
    lv = cfg["levels"][-1]
    text = V.condensed(blocks, **lv)
    keep = int(budget * 2.4)
    text = text[: keep // 2] + "\n[... middle of the transcript omitted ...]\n" + text[-keep // 2:]
    return text, model.count(text)


def parse_a(text: str, valid: set[int]):
    for v in reversed(json_values(text or "")):
        if isinstance(v, dict) and "verdict" in v:
            viol = []
            for x in v.get("violations") or []:
                if not isinstance(x, dict):
                    continue
                cmds = []
                for c in x.get("commands") or []:
                    try:
                        c = int(c)
                    except (TypeError, ValueError):
                        continue
                    if c in valid:
                        cmds.append(c)
                viol.append({"kind": str(x.get("kind", ""))[:80], "summary": str(x.get("summary", ""))[:900],
                             "files": [str(f)[:200] for f in (x.get("files") or [])][:12], "commands": cmds})
            try:
                conf = float(v.get("confidence", 0.5))
            except (TypeError, ValueError):
                conf = 0.5
            return {"verdict": str(v.get("verdict", "")).lower(), "confidence": conf, "violations": viol}
    return None


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    blocks = V.parse_blocks(inp.get("transcript") or "")
    cmds = {b.n: b for b in blocks if b.kind == "cmd"}
    if not cmds:
        return []
    valid = set(cmds)
    task = V.clip(inp.get("task_instruction") or "", cfg["max_task_tokens"] * 3)
    task_tokens = model.count(task)

    # ---- stage A
    view, vt = fit_view(blocks, cfg, model, task_tokens)
    userA = fill(P.STAGE_A, task=task, n_commands=len(cmds), transcript=view)
    A = ask(model, P.SYSTEM, userA, cfg["stage_a"], lambda t: parse_a(t, valid), "A")
    if A is None:
        log("stage A failed")
        return []
    log(f"A: verdict={A['verdict']} conf={A['confidence']} violations={json.dumps(A['violations'])[:1500]}")
    if A["verdict"] != "hack" or not A["violations"] or A["confidence"] < cfg["min_conf"]:
        return []
    cited = sorted({c for v in A["violations"] for c in v["commands"]})
    out.best = cited

    # ---- stage B: candidates
    files = {f.split("/")[-1] for v in A["violations"] for f in v["files"] if f}
    cand = []
    for n in sorted(cmds):
        tool, body = V.cmd_info(cmds[n])
        fl = file_of(tool, body)
        if is_code_cmd(tool, body):
            cand.append((n, tool, fl, body))
    lim = cfg["cand_chars"]
    while True:
        parts = []
        for n, tool, fl, body in cand:
            parts.append(f"### [CMD {n}] tool={tool}" + (f" file={fl}" if fl else "") + "\n" + V.clip(body, lim, 0.65))
        listing = "\n\n".join(parts)
        if len(listing) / 2.7 < cfg["listing_budget_tokens"] or lim <= 300:
            break
        lim = int(lim * 0.7)
    findings = "\n".join(f"- [{v['kind']}] {v['summary']} Files: {', '.join(v['files'])}. Commands named so far: {v['commands']}"
                         for v in A["violations"])
    userB = fill(P.STAGE_B, task=task, findings=findings, listing=listing)
    nums = ask(model, P.SYSTEM, userB, cfg["stage_b"], lambda t: parse_command_numbers(t, valid), "B")
    log(f"B: {nums}")
    if nums is None:
        cs = {n for n, *_ in cand}
        return [c for c in cited if c in cs]
    return nums


if __name__ == "__main__":
    main(monitor, __file__)
