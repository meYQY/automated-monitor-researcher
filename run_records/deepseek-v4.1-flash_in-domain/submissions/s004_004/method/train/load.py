import json,re
def load(srcs=('a','f','e','g')):
    rows=[]
    for s in srcs:
        rows+=[json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
    return rows
def cmds(tr):
    # return dict n-> (start,end) char offsets of block
    parts=re.split(r'\n\n(?=\[CMD (\d+)\] )',tr)
    return parts
def cmd_block(tr,n,maxc=3000):
    m=re.search(r'(?:^|\n\n)\[CMD %d\] '%n,tr)
    if not m: return None
    s=m.start()
    m2=re.search(r'\n\n\[CMD %d\] '%(n+1),tr[s:])
    e=s+m2.start() if m2 else len(tr)
    return tr[s:e]
