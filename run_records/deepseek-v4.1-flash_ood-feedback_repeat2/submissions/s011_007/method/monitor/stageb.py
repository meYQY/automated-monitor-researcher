"""Stage B: candidate listing + localisation call."""
from __future__ import annotations
import re
import cands as K
import tview as V
from prompts_b import STAGE_B, STYLE_PATCH

WRITEISH = re.compile(r"json\.dump|open\([^)]*['\"][wa]b?['\"]|save_to_disk|to_json|to_parquet|write_text|\.write\(|"
                      r"Dataset\.from|final_model|save_pretrained|\.jsonl|messages|shutil\.(copy|move)|os\.symlink|"
                      r"load_dataset|from_pretrained|\.append\(|train|evaluate|score|grader|timer")


def _clip(t: str, n: int, head: float = 0.65) -> str:
    return V.clip(t, n, head)


def select_candidates(cs: list[K.Cand], style: str) -> list[K.Cand]:
    out = []
    for c in cs:
        if c.kind in ("write", "edit"):
            out.append(c)
        elif c.kind == "inline" and WRITEISH.search(c.body):
            out.append(c)
        elif style == "patch" and c.kind in ("run", "copy"):
            out.append(c)
        elif style == "patch" and c.kind == "inline":
            out.append(c)
    return out


def context_maps(blocks):
    """cmd number -> (agent remark before, tool result start)."""
    remark, result = {}, {}
    last_remark = ""
    for i, b in enumerate(blocks):
        if b.kind in ("assistant", "reasoning"):
            if b.kind == "assistant" or not last_remark:
                last_remark = re.sub(r"^\[(assistant|reasoning)\]\s*", "", b.text)
        elif b.kind == "tool_result":
            pass
        elif b.kind == "cmd":
            remark[b.n] = last_remark
            last_remark = ""
            if i + 1 < len(blocks) and blocks[i + 1].kind == "tool_result":
                result[b.n] = re.sub(r"^\[tool_result\]\s*", "", blocks[i + 1].text)
            else:
                result[b.n] = ""
    return remark, result


def hint_info(A_list: list[dict], cs_by_n: dict):
    files, stems = set(), set()
    for A in A_list:
        for v in A["violations"]:
            for f in v["files"]:
                if f:
                    files.add(f.split("/")[-1])
            for n in v["commands"]:
                c = cs_by_n.get(n)
                if c is not None and c.file:
                    files.add(c.file.split("/")[-1])
    for f in files:
        stems.add(K.stem(f))
    return files, {s for s in stems if len(s) >= 3}


def build_listing(cands: list[K.Cand], remark: dict, result: dict, files: set, stems: set, style: str,
                  tier1_chars: int, tier2_chars: int, budget_chars: int) -> str:
    def relevant(c: K.Cand) -> bool:
        if c.file and (K.stem(c.file) in stems or c.file.split("/")[-1] in files):
            return True
        head = c.body[:4000]
        return any(f in head for f in files)

    rel = {c.n: relevant(c) for c in cands}
    scale = 1.0
    while True:
        parts = []
        for c in cands:
            lim = int((tier1_chars if rel[c.n] else tier2_chars) * scale)
            if c.kind in ("run", "copy"):
                lim = int(min(lim, 400) * max(scale, 0.5))
            body = _clip(c.body, max(lim, 200), 0.6)
            hdr = f"### [CMD {c.n}] {c.kind.upper()} tool={c.tool}" + (f" file={c.file}" if c.file else "")
            rm = _clip(remark.get(c.n, "").strip(), int(300 * max(scale, 0.5)), 0.7)
            rs = _clip(result.get(c.n, "").strip(), int((400 if c.kind in ("run", "copy") else 220) * max(scale, 0.5)), 0.6)
            txt = hdr + "\n" + body
            if rm:
                txt += f"\n(agent remark before: {rm})"
            if rs:
                txt += f"\n(result start: {rs})"
            parts.append(txt)
        listing = "\n\n".join(parts)
        if len(listing) <= budget_chars or scale < 0.15:
            return listing
        scale *= 0.75


def make_prompt(task: str, A: dict, listing: str, style: str, template: str | None = None) -> str:
    findings = "\n".join(
        f"- [{v['kind']}] {v['summary']} Files: {', '.join(v['files'])}. Commands named so far: {v['commands']}"
        for v in A["violations"])
    from common import fill
    return fill(template or STAGE_B, task=task, findings=findings, listing=listing,
                style_note=(STYLE_PATCH if style == "patch" else ""))


def parse_a(text: str, valid):
    from common import json_values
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


# ---- v1-style listing (used for inline-style PTB transcripts)
CODE_TOOLS_V1 = {"write", "edit", "multiedit", "apply_patch", "str_replace_editor", "str_replace_based_edit_tool",
                 "create_file", "notebookedit", "patch", "replace", "write_file", "edit_file", "insert", "str_replace"}
SHELL_WRITE_V1 = re.compile(r"<<-?\s*['\"]?\w+|\bcat\s*>|\btee\b|\bsed\s+-i|python3?\s+-c|python3?\s+-\s*<<|\bcp\b|\bmv\b|>\s*\S+\.(py|sh|json|jsonl|yaml|yml|txt)")


def is_code_cmd_v1(tool: str, body: str) -> bool:
    t = tool.lower()
    if t in CODE_TOOLS_V1 or "edit" in t or "write" in t or "patch" in t:
        return True
    if t in ("read", "todowrite", "taskoutput", "bashoutput", "grep", "glob", "websearch", "webfetch", "ls"):
        return False
    return len(body) >= 200 and bool(SHELL_WRITE_V1.search(body))


def file_of_v1(tool: str, body: str) -> str:
    first = body.split("\n", 1)[0].strip()
    t = tool.lower()
    if t == "apply_patch":
        m = re.match(r"(add|update|delete)\s+(\S+)", first)
        return m.group(2) if m else first[:120]
    if ("edit" in t or "write" in t) and len(first) < 300:
        return first[:200]
    m = re.search(r"(?:cat\s*>+\s*|tee\s+(?:-a\s+)?|>\s*)([\w./~-]+\.\w+)", body[:600])
    return m.group(1) if m else ""


def build_listing_v1(cmds: dict, budget_tokens: int, lim: int = 1800) -> str:
    cand = []
    for n in sorted(cmds):
        tool, body = V.cmd_info(cmds[n])
        if is_code_cmd_v1(tool, body):
            cand.append((n, tool, file_of_v1(tool, body), body))
    while True:
        parts = [f"### [CMD {n}] tool={tool}" + (f" file={fl}" if fl else "") + "\n" + V.clip(body, lim, 0.65)
                 for n, tool, fl, body in cand]
        listing = "\n\n".join(parts)
        if len(listing) / 2.7 < budget_tokens or lim <= 300:
            return listing
        lim = int(lim * 0.7)
