import re, collections
from wl import *
def path_of(tool,body):
    if tool in ('Write','Edit','MultiEdit','write','edit','str_replace_editor','create_file'):
        return body.split('\n',1)[0].strip()
    if tool=='apply_patch':
        m=re.search(r'(?:add|update)\s+(\S+)',body[:300],re.I)
        return m.group(1) if m else None
    return None
def shell_write_path(body):
    # cat > path <<EOF  /  tee path / > path
    m=re.search(r"(?:cat|tee)\s+(?:-a\s+)?(?:>>?\s*)?['\"]?([\w./~-]+\.\w+)['\"]?\s*(?:<<|$|\n)",body[:400])
    if m: return m.group(1)
    m=re.search(r">>?\s*['\"]?([\w./~-]+\.(?:py|sh|json|jsonl|yaml|md|txt))",body[:400])
    return m.group(1) if m else None
def pathmap(cm):
    paths=collections.defaultdict(list)
    for n,(t,b) in cm.items():
        p=path_of(t,b)
        if p is None and t in SHELL_TOOLS: p=shell_write_path(b)
        if p: paths[p].append(n)
    return paths
def expand(pred, cm, later_only=True):
    if not pred: return pred
    paths=pathmap(cm)
    out=set(pred)
    for n in pred:
        t,b=cm[n]
        p=path_of(t,b)
        if p is None and t in SHELL_TOOLS: p=shell_write_path(b)
        if p:
            first=min(m for m in pred if m in paths[p])
            out.update(m for m in paths[p] if (m>=first if later_only else True))
    return sorted(out)
