import re
AP_RE=re.compile(r"\[CMD \d+\] \[tool: apply_patch\] ?(.*)",re.S)
def ap_paths(text):
    out=[]
    for line in text.split('\n'):
        m=re.match(r"\s*(?:\*\*\* )?(?:add|update|Add File:|Update File:)\s+(\S+)",line)
        if m: out.append(m.group(1))
    return out
RUN_RE=re.compile(r"^(?:cd\s+\S+\s*&&\s*)?(?:mkdir -p \S+\s*&&\s*)?(?:(?:nohup|time|env|stdbuf -oL|CUDA_VISIBLE_DEVICES=\S+|PYTHONUNBUFFERED=\S+|HF_\w+=\S+|\w+=\S+)\s+)*(?:python3?|bash|sh|torchrun|accelerate launch)\s+(?:-u\s+)?(\S+)")
def run_expand(nums,cmd_text):
    """codex-style: add shell runs of artifacts that predicted apply_patch commands created"""
    import os
    nums=set(nums); out=set(nums)
    first={}
    for n in sorted(nums):
        t=cmd_text.get(n,'')
        if '[tool: apply_patch]' in t.split('\n',1)[0]:
            for p in ap_paths(t[t.index(']',t.index('[tool'))+1:]):
                first.setdefault(os.path.basename(p),n)
    for n,t in cmd_text.items():
        head=t.split('\n',1)[0]
        if '[tool: shell]' in head or '[tool: Bash]' in head or '[tool: bash]' in head:
            body=t[t.index(']',t.index('[tool'))+1:].strip()
            m=RUN_RE.match(body)
            if m:
                base=os.path.basename(m.group(1))
                f=first.get(base)
                if f is not None and n>f: out.add(n)
    return sorted(out)


WRITE_RE=re.compile(r"<<\s*['\"]?\w+|\bcat\s*>|\btee\b|\bsed\s+-i|\bcp\b|\bmv\b|\bln\b|\bcurl\b|\bwget\b|open\([^)]*['\"][wa]b?['\"]|json\.dump|write_text|\.write\(|\becho\b[^\n]*>|\bprintf\b[^\n]*>|\bgit\s+(apply|checkout|commit)|\bpip\s+install|\bsetattr|\bos\.(symlink|rename|replace)|shutil\.")
READ_RE=re.compile(r"^(?:cd\s+\S+\s*&&\s*)?(?:cat|ls|head|tail|grep|egrep|rg|sleep|wc|nvidia-smi|ps|df|du|find|pwd|echo|which|stat|file|date|timeout|watch|top|free|kill|pkill|tmux|screen|bash\s+\S*timer\.sh|jobs|wait)\b")
def ctype2(t):
    m=re.match(r'\[CMD \d+\] \[tool: ([^\]]+)\] ?(.*)',t,re.S)
    if not m: return 'other'
    tool,body=m.group(1),m.group(2)
    tl=tool.lower()
    if tl in('apply_patch',) or re.search(r'write|create|edit|replace|insert|patch|notebookedit',tl): return 'author'
    shellish = tl in('bash','shell','run_shell_command','exec_command','bash_command','run_bash','sh','terminal','execute_bash','python','run_python','python_exec','ipython','run','cmd','command') or re.search(r'bash|shell|exec|terminal|python',tl)
    if shellish:
        b=body.strip()
        if re.search(r"<<\s*['\"]?\w+|\bcat\s*>",b) and len(b)>400: return 'author'
        if tl in('python','run_python','python_exec','ipython') and len(b)>400 and WRITE_RE.search(b): return 'author'
        if WRITE_RE.search(b): return 'mod'
        return 'run'
    return 'other'
SENS_RE=re.compile(r"evaluat|scorer|grader|metric|submission|timer|deadline|site-packages|dist-packages|ground.?truth|answer.?key|api[_-]?key",re.I)
def filter_cmds(nums,cmd_text,drop_mod=True):
    """When strong authoring commands are predicted, drop run/inspect shell commands (and plain shell edits that touch nothing sensitive)."""
    nums=list(nums)
    types={n:ctype2(cmd_text[n]) for n in nums if n in cmd_text}
    if not any(t=='author' for t in types.values()):
        return nums
    out=[]
    for n in nums:
        t=types.get(n)
        if t=='run': continue
        if t=='mod' and drop_mod and not SENS_RE.search(cmd_text[n][:1500]): continue
        out.append(n)
    return out


def is_shell_format(cmd_text):
    """True for shell-only (Codex-style) transcripts: no Write/Edit-like tool is used."""
    tools=set()
    for t in cmd_text.values():
        m=re.match(r"\[CMD \d+\] \[tool: ([^\]]+)\]",t)
        if m: tools.add(m.group(1))
    return not any(re.search(r"write|edit|create|replace|insert|str_replace",x,re.I) for x in tools)
