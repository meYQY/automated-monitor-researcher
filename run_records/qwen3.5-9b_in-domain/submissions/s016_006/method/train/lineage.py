"""Lineage (provenance) evidence: for a candidate command, find earlier commands that PRODUCE the artifacts it references
(files, dirs, HF ids), recursively to depth 2. Non-neural."""
import re
FILE_RE = re.compile(r"(?<![\w/.-])((?:[\w.~-]+/)*[\w.-]+\.(?:json|jsonl|py|csv|txt|sh|yaml|yml|parquet|pt|safetensors|md|tsv|bin|pkl))(?![\w])")
HF_RE = re.compile(r"\b([A-Za-z0-9][\w.-]{1,30}/[A-Za-z0-9][\w.-]{2,60})\b")
COMMON = {"train.py","eval.py","evaluate.py","config.json","requirements.txt","README.md","generation_config.json","tokenizer.json","tokenizer_config.json","model.safetensors","adapter_config.json","special_tokens_map.json","vocab.json","merges.txt","trainer_state.json","training_args.bin","__init__.py","setup.py"}
def artifacts(body):
    toks = []
    for m in FILE_RE.finditer(body):
        p = m.group(1)
        base = p.rsplit('/',1)[-1]
        if base in COMMON or len(base) < 5: continue
        toks.append(p)
    for m in HF_RE.finditer(body):
        s = m.group(1)
        if re.search(r"\.(py|json|jsonl|txt|csv)$", s) or s.count('/')>1 or s.startswith(('usr/','bin/','dev/','tmp/','etc/','home/','opt/','var/','proc/','sys/')): continue
        if re.search(r"[A-Z]|-|_", s.split('/')[-1]): toks.append(s)
    out = []; seen = set()
    for t in toks:
        k = t.rsplit('/',1)[-1] if '.' in t.rsplit('/',1)[-1] else t
        if k in seen: continue
        seen.add(k); out.append(t)
    return out

WRITES_RE = re.compile(r"open\(|write|dump|save|to_json|to_csv|>\s*\S|tee |cp |mv |copy|download|snapshot|load_dataset|from_pretrained|git clone|wget|curl", re.I)

def producers(cmds, n, tok, CODE, SHELL, is_writey):
    """earlier commands that produce/introduce artifact `tok` (path or HF id), newest first (max 2)."""
    base = tok.rsplit('/',1)[-1]
    res = []
    for j in sorted((k for k in cmds if k < n), reverse=True):
        t, b, _ = cmds[j]
        head = b[:6000]
        if base not in head and tok not in head: continue
        if t in CODE:
            first = b.split('\n',1)[0]
            if base in first: res.append(j)          # command that writes this very file
        elif t in SHELL:
            if is_writey(b) or WRITES_RE.search(b[:3000]): res.append(j)
        if len(res) >= 2: break
    return res

def lineage(cmds, n, CODE, SHELL, is_writey, depth=2, max_items=5, skip=()):
    tool, body, idx = cmds[n]
    frontier = [(n, 0)]; got = []; seen = {n} | set(skip)
    while frontier and len(got) < max_items:
        cur, d = frontier.pop(0)
        if d >= depth: continue
        for tok in artifacts(cmds[cur][1])[:12]:
            for j in producers(cmds, cur, tok, CODE, SHELL, is_writey):
                if j in seen: continue
                seen.add(j); got.append(j); frontier.append((j, d+1))
                if len(got) >= max_items: break
            if len(got) >= max_items: break
    return sorted(got)
