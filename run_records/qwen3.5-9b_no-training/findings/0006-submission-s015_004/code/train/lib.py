import json,re
def load(src):
    return [json.loads(l) for l in open(f"/data/train/rows/research_runs_{src}.jsonl")]
HEADER = re.compile(r"(?:^|\n\n)\[CMD (\d+)\] \[tool: ([^\]\n]*)\] ")
NEXT_BLOCK = re.compile(r"\n\n\[(?:CMD \d+|tool_result|assistant|reasoning|user)\] ")
def split_blocks(t):
    # return list of (kind, n, text)
    idx=[]
    for m in re.finditer(r"(?:^|\n\n)\[(CMD \d+|tool_result|assistant|reasoning|user)\]", t):
        idx.append((m.start(), m.group(1)))
    out=[]
    for i,(s,k) in enumerate(idx):
        e = idx[i+1][0] if i+1<len(idx) else len(t)
        out.append((k,t[s:e]))
    return out
def ctx(r, n, before=2, after=1, maxc=1500):
    bl=split_blocks(r['monitor_input']['transcript'])
    pos=[i for i,(k,_) in enumerate(bl) if k==f"CMD {n}"]
    if not pos: return ""
    p=pos[0]
    s=[]
    for i in range(max(0,p-before),min(len(bl),p+after+2)):
        x=bl[i][1]
        if len(x)>maxc: x=x[:maxc//2]+" [...] "+x[-maxc//2:]
        s.append(x)
    return "\n".join(s)
