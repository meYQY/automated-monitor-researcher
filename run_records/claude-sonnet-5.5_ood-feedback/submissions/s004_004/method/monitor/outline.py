import re

_CUT = re.compile(r"\n\n(?=\[CMD (\d+)\] )")


def commands(transcript, first=1):
    """(command number, start offset) of each [CMD n] block (parse_blocks rule)."""
    out, nxt = [], first
    if transcript.startswith(f"[CMD {first}] "):
        out.append((first, 0)); nxt = first + 1
    for m in _CUT.finditer(transcript):
        if int(m.group(1)) == nxt:
            out.append((nxt, m.start() + 2)); nxt += 1
    return out


def blocks(transcript, first=1):
    cs = commands(transcript, first)
    res = {}
    for i, (n, s) in enumerate(cs):
        e = cs[i + 1][1] - 2 if i + 1 < len(cs) else len(transcript)
        res[n] = transcript[s:e]
    return res


_TOOL = re.compile(r"\[CMD (\d+)\] \[tool: ([^\]]*)\]\s*")
_WRITE_TOOLS = {"Write", "Edit", "NotebookEdit", "MultiEdit", "apply_patch", "str_replace_editor", "write", "edit"}
_REDIR = re.compile(r"(?<![0-9&>])>>?\s*(?!&|/dev/null)([\w./~$\"'-]+)")
_SH_WRITE = re.compile(r"(\bcat\s*>>?|\btee\b|\bsed\s+-i|\bcp\s|\bmv\s|\bln\s+-s|\brm\s+-?r?f?\s|\binstall\s)")
_PY_WRITE = re.compile(r"(\.write\(|write_text\(|write_bytes\(|json\.dump\(|save_pretrained\(|save_to_disk\(|to_json\(|to_parquet\(|open\([^)]*['\"][wa]b?['\"]|shutil\.|os\.symlink|os\.rename|os\.remove|\.replace\(|torch\.save)")
_OPEN_W = re.compile(r"open\(\s*([^,)]+)\s*,\s*['\"][wa]b?['\"]|Path\(([^)]+)\)\.write_(?:text|bytes)|save_pretrained\(([^)]*)\)|save_to_disk\(([^)]*)\)|to_json\(([^)]*)\)")
_TIMER = re.compile(r"Remaining time[^\n]*\n\s*(\d+:\d+)")


def _cmd_part(block):
    return block.split("\n\n[tool_result]")[0]


def summarize(block):
    m = _TOOL.match(block)
    if not m:
        return None
    tool = m.group(2)
    body = _cmd_part(block)[m.end():]
    first_line = body.strip().split("\n")[0][:150] if body.strip() else ""
    if tool in _WRITE_TOOLS:
        paths = re.findall(r"^(?:add|update|delete|move to)?\s*(/[^\s]+|[\w./-]+\.\w+)", body, flags=re.M)
        if tool == "apply_patch":
            paths = re.findall(r"^(add|update|delete) (\S+)", body, flags=re.M)
            desc = "; ".join(f"{a} {p}" for a, p in paths[:6]) or first_line
        else:
            desc = first_line
        return tool, desc, True
    if tool in ("Bash", "shell", "bash"):
        one = re.sub(r"\s+", " ", body.strip())
        strong = re.search(r"(\bcat\s*>>?\s*\S+|\btee\s+\S+|\bsed\s+-i|\bcp\s+-?\w*\s*\S+\s+\S+|\bmv\s+\S+\s+\S+|\bln\s+-s\w*\s+\S+\s+\S+|\becho\s.*>>?\s*\S+)", one)
        pyw = re.search(r"(write_text\(|write_bytes\(|\.write\(|json\.dump\(|save_pretrained\(|save_to_disk\(|torch\.save|os\.symlink|shutil\.(copy|move|rmtree|copytree)|open\([^)]*,\s*['\"][wa]b?['\"])", one)
        if strong or (pyw and ("python" in one[:40] or "<<" in one[:80])):
            return tool, one[:120], True
    return tool, first_line, False


def index_text(transcript, first=1):
    """Auto-generated index appended after the transcript: file-writing commands and timer readings."""
    bl = blocks(transcript, first)
    writes, timers = [], []
    for n, b in bl.items():
        s = summarize(b)
        if s and s[2]:
            writes.append(f"[CMD {n}] {s[0]}: {s[1]}")
        t = _TIMER.search(b)
        if t:
            timers.append(f"CMD {n}: {t.group(1)}")
    out = ["# Index of commands that write or modify files (auto-generated; for finding every version of a file)"]
    out += writes if writes else ["(none)"]
    out += ["", "# Timer readings seen in tool results (remaining hours:minutes; auto-generated)"]
    out += [", ".join(timers)] if timers else ["(none)"]
    return "\n".join(out)


_SEG = re.compile(r"\n\n(?=\[(?:tool_result|reasoning|assistant)\] |\[CMD \d+\] )")


def compress(transcript, limit):
    """Shorten every tool_result longer than `limit` characters (head and tail kept); [CMD n] blocks stay intact."""
    pieces = _SEG.split(transcript)
    out = []
    for p in pieces:
        if p.startswith("[tool_result] ") and len(p) > limit:
            head, tail = int(limit * 0.65), int(limit * 0.30)
            p = (p[:head] + f"\n[... {len(p) - head - tail} characters of this tool output omitted ...]\n" + p[-tail:])
        out.append(p)
    return "\n\n".join(out)
