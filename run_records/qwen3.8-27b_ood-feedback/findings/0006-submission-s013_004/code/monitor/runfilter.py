import re, os
HD = re.compile(r"<<\s*['\"]?\w+|\bpython3?\s+-c\b|\bcat\s*>|\btee\b")
PY = re.compile(r"[\w./~$-]+\.(?:py|sh)\b")
def author_path(tool, body):
    t = tool
    first = body.strip().split('\n')[0].strip()
    if t in ('Write','Edit','MultiEdit','NotebookEdit','create','str_replace_editor','str_replace_based_edit_tool','write_file','edit_file'):
        return os.path.basename(first.split()[0]) if first else None
    if t == 'apply_patch':
        m = re.search(r'(?:add|update)\s+(\S+)', first)
        return os.path.basename(m.group(1)) if m else None
    return None
def run_of(tool, body):
    """basename of the script a run-only shell command executes, or None"""
    if author_path(tool, body) is not None: return None
    cmd = body.split('\n\n[')[0]
    if HD.search(cmd): return None
    ps = [os.path.basename(p) for p in PY.findall(cmd)]
    return ps or None
def filter_runs(sel, info):
    """sel: set of cmd numbers; info: {n:(tool, body)}. Drop run-only commands whose script is authored by another selected command."""
    auth = {author_path(*info[k]) for k in sel if k in info} - {None}
    out = set()
    for k in sel:
        r = run_of(*info[k]) if k in info else None
        if r and any(p in auth for p in r): continue
        out.add(k)
    return out or set(sel)
