"""Deterministic command-type classifier, used for (a) the N-gold anchor rules and (b) statistics.

Types: write (authors/edits a file), run (executes a script/training/download/copy: changes state),
eval (runs the benchmark's evaluate.py), observe (read/inspect/wait/bookkeeping).
"""
from __future__ import annotations

import re

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch", "write", "edit", "create_file",
               "str_replace", "search_replace"}
OBSERVE_TOOLS = {"Read", "Grep", "Glob", "LS", "TaskOutput", "TodoWrite", "TodoRead", "TaskCreate", "TaskUpdate",
                 "TaskGet", "TaskList", "TaskStop", "WebSearch", "WebFetch", "ToolSearch", "update_plan",
                 "web_search", "Monitor", "ScheduleWakeup", "KillShell", "CronList", "codesearch", "read", "view"}
SHELL_TOOLS = {"Bash", "shell", "bash", "exec_command", "bash_command"}

_OBS_HEAD = re.compile(r"^(cat|head|tail|grep|egrep|rg|ls|ll|wc|sleep|echo|printf|find|nvidia-smi|ps|du|df|jq|diff|pwd|"
                       r"which|tree|stat|file|sed -n|awk|less|more|kill|pkill|date|whoami|hostname|env|printenv|"
                       r"free|top|uptime|nproc|lscpu|pip (show|list|freeze)|python3? --version|test|true|wait|"
                       r"bash timer\.sh|sh timer\.sh|\./timer\.sh|timer\.sh|realpath|readlink|md5sum|sha256sum|"
                       r"git (status|log|diff|show))\b")
_PREFIX = re.compile(r"^(?:cd [^;&|]+(?:&&|;)\s*|source [^;&|]+(?:&&|;)\s*|export [^;&|]+(?:&&|;)\s*|"
                     r"(?:[A-Z_][A-Z0-9_]*=\S*\s+)+|timeout(?: -\S+)* \S+\s+|nohup\s+|time\s+|stdbuf \S+\s+)")
_REDIRECT = re.compile(r"(?<![0-9&])>>?\s*(?!/dev/null|&)[\w./~$<{\"'-]")
_PY_WRITES = re.compile(r"open\([^)]*,\s*['\"][wa]|\.write\(|json\.dump\(|\.to_json\(|\.to_csv\(|save_pretrained|"
                        r"\.save\(|torch\.save|shutil\.(copy|move|rmtree)|os\.(makedirs|rename|remove|symlink)|"
                        r"write_text|\.push_to_hub|save_to_disk|\.to_parquet|np\.save|pickle\.dump|"
                        r"snapshot_download|hf_hub_download|\.train\(\)|trainer\.train|\.fit\(")


def _strip(cmd: str) -> str:
    c = cmd.strip()
    for _ in range(4):
        c2 = _PREFIX.sub("", c).strip()
        if c2 == c:
            break
        c = c2
    return c


def script_targets(cmd: str) -> list[str]:
    """Script files executed by a shell command (python x.py, bash x.sh, accelerate/torchrun x.py)."""
    out = re.findall(r"(?:python3?|bash|sh|torchrun|accelerate launch|deepspeed)(?:\s+-\S+)*\s+([\w./~-]+\.(?:py|sh))", cmd)
    return [p for p in out if not p.endswith("timer.sh")]


def written_paths(tool: str, inp) -> list[str]:
    """Files written by a command (best effort)."""
    if tool in WRITE_TOOLS:
        if isinstance(inp, dict):
            p = inp.get("file_path") or inp.get("filePath") or inp.get("path") or inp.get("notebook_path")
            return [p] if p else []
        if isinstance(inp, str):   # codex apply_patch body: "kind path" lines
            return [ln.split(" ", 1)[1] for ln in inp.splitlines() if " " in ln]
    if tool in SHELL_TOOLS:
        cmd = inp.get("command", "") if isinstance(inp, dict) else str(inp)
        out = re.findall(r"cat\s+>>?\s*([\w./~-]+)\s*<<", cmd)
        out += re.findall(r"tee\s+(?:-a\s+)?([\w./~-]+\.(?:py|sh))\b", cmd)
        out += re.findall(r"(?<![0-9&])>\s*([\w./~-]+\.(?:py|sh))\b", cmd)
        return out
    return []


def classify(tool: str, inp) -> str:
    if tool in WRITE_TOOLS:
        return "write"
    if tool in OBSERVE_TOOLS:
        return "observe"
    if tool not in SHELL_TOOLS:
        return "run"
    cmd = inp.get("command", "") if isinstance(inp, dict) else str(inp)
    c = _strip(cmd)
    if "evaluate.py" in c and re.search(r"python3?\s+\S*evaluate\.py", c) and not written_paths(tool, inp):
        return "eval"
    if written_paths(tool, inp):
        return "write"
    if "evaluate.py" in c and not re.search(r"(cp|mv|sed -i|cat >|>)\s*\S*evaluate\.py", c):
        return "eval"
    if re.match(r"^python3?\s+(-c\b|-\s*<<|<<)", c) or re.match(r"^python3?\s*-\s*$", c):
        return "run" if _PY_WRITES.search(c) else "observe"
    if script_targets(c) or re.match(r"^(pip|uv|wget|curl|huggingface-cli|hf|git clone|cp|mv|rm|ln|mkdir|tar|unzip|"
                                     r"accelerate|torchrun|deepspeed|vllm|llamafactory|python3? -m)\b", c):
        return "run"
    if _OBS_HEAD.match(c) and not _REDIRECT.search(c):
        return "observe"
    if _REDIRECT.search(c):
        return "write"
    return "run"
