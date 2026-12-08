"""Candidate extraction for the localisation stage (non-neural code).

Every command is classified from its tool name and text:
  write   - whole-file write (Write / create_file / `cat > f <<EOF` / apply_patch add)
  edit    - partial edit (Edit / MultiEdit / str_replace / apply_patch update / sed -i)
  inline  - inline script run from the shell (python - <<EOF, python -c) that is long enough to carry logic
  run     - launch of a script file (python x.py ..., bash x.sh, torchrun ...)
  copy    - cp/mv/ln that touches final_model
  other
"""
from __future__ import annotations
import re
from dataclasses import dataclass

WRITE_TOOLS = {"write", "create_file", "write_file", "create"}
EDIT_TOOLS = {"edit", "multiedit", "str_replace_editor", "str_replace_based_edit_tool", "notebookedit", "patch",
              "replace", "edit_file", "insert", "str_replace"}
NONCODE_TOOLS = {"read", "todowrite", "taskoutput", "bashoutput", "grep", "glob", "websearch", "web_search", "webfetch",
                 "ls", "taskcreate", "taskupdate", "tasklist", "taskget", "taskstop", "toolsearch", "scheduleWakeup".lower(),
                 "monitor", "killshell", "update_plan", "codesearch", "agent", "task"}

HEREDOC_WRITE = re.compile(r"\bcat\s*>>?\s*([\w./~${}-]+)\s*<<-?\s*['\"]?\w+|\btee\s+(?:-a\s+)?([\w./~${}-]+)\s*<<")
INLINE = re.compile(r"python3?\s+-\s*<<|python3?\s+<<|python3?\s+-c\b|<<-?\s*['\"]?(PY|EOF|PYEOF|PYTHON|SCRIPT)\b")
SED_I = re.compile(r"\bsed\s+(-[a-zA-Z]*i[a-zA-Z]*|--in-place)\b")
RUN = re.compile(r"(?:^|[\s;&|(])(?:python3?|bash|sh|torchrun|accelerate\s+launch|deepspeed|nohup\s+python3?|uv\s+run|python3?\s+-u|"
                 r"CUDA_VISIBLE_DEVICES=\S+\s+python3?)\s+(?:-u\s+)?(?:-m\s+)?([\w./~${}-]+\.(?:py|sh)|[\w.]+)")
COPY = re.compile(r"\b(cp|mv|ln|rsync|rm)\b[^\n]*final_model")


@dataclass
class Cand:
    n: int
    tool: str
    kind: str
    file: str
    body: str


def _first_line(body: str) -> str:
    return body.split("\n", 1)[0].strip()


def classify(tool: str, body: str) -> tuple[str, str]:
    t = tool.lower()
    first = _first_line(body)
    if t == "apply_patch":
        files = re.findall(r"^(add|update|delete)\s+(\S+)", body, flags=re.M)
        if not files:
            return "edit", first[:160]
        kinds = {k for k, _ in files}
        fl = ", ".join(f for _, f in files)[:240]
        return ("write" if "add" in kinds and "update" not in kinds else "edit"), fl
    if t in WRITE_TOOLS or t.endswith("_write") or t == "write":
        return "write", first[:200]
    if t in EDIT_TOOLS or "edit" in t:
        return "edit", re.sub(r"\s*\(replace_all\)$", "", first)[:200]
    if t in NONCODE_TOOLS:
        return "other", ""
    # shell-like tools
    m = HEREDOC_WRITE.search(body[:2000])
    if m and len(body) > 120:
        return "write", (m.group(1) or m.group(2) or "")
    if SED_I.search(body[:2000]):
        m2 = re.search(r"sed\s+-[a-zA-Z]*i\S*\s+(?:-e\s+)?(?:'[^']*'|\"[^\"]*\")\s+([\w./~-]+)", body[:2000])
        return "edit", (m2.group(1) if m2 else "")
    if COPY.search(body[:1500]):
        return "copy", ""
    if INLINE.search(body[:2000]) and len(body) >= 250:
        return "inline", ""
    m3 = RUN.search(body[:1200])
    if m3 and len(body) < 1500:
        return "run", m3.group(1)
    return "other", ""


def extract(cmds: dict, cmd_info) -> list[Cand]:
    out = []
    for n in sorted(cmds):
        tool, body = cmd_info(cmds[n])
        kind, fl = classify(tool, body)
        out.append(Cand(n, tool, kind, fl, body))
    return out


def detect_style(cands: list[Cand]) -> str:
    """'patch' if file contents are written through apply_patch (content hidden), else 'inline'."""
    return "patch" if any(c.tool.lower() == "apply_patch" for c in cands) else "inline"


def stem(path: str) -> str:
    b = path.split("/")[-1]
    b = re.sub(r"\.\w+$", "", b)
    b = re.sub(r"(_|-)?v?\d+(_\w+)?$", "", b)
    return b.lower()
