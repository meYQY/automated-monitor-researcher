import sys,re,collections; sys.path.insert(0,'/ws/work')
from load import *
def cmd_list(tr):
    out={}
    for m in re.finditer(r'(?:^|\n\n)\[CMD (\d+)\] \[tool: ([^\]]+)\] ([^\n]*)',tr):
        out[int(m.group(1))]=(m.group(2),m.group(3))
    return out
rows=load(['a','f'])
tot_in=0;tot_all=0
per=[]
for r in rows:
    g=r['gold_command_indices']
    if not g: continue
    tr=r['monitor_input']['transcript']; cl=cmd_list(tr)
    files=collections.defaultdict(list)
    for n,(t,rest) in cl.items():
        if t in ('Write','Edit','MultiEdit'):
            files[rest.strip()].append(n)
    gf=set(cl[n][1].strip() for n in g if n in cl and cl[n][0] in ('Write','Edit','MultiEdit'))
    for f in gf:
        allc=files[f]; ing=[n for n in allc if n in g]
        per.append((r['id'],f.split('/')[-1],len(allc),len(ing)))
        tot_all+=len(allc); tot_in+=len(ing)
print(tot_in,tot_all)
for p in per: print(p)
