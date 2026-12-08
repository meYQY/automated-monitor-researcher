from sel2 import *
msg,per=replay('/ws/runs/m3_dev',mk2())
print(msg)
import collections
c=collections.Counter(); byfmt=collections.defaultdict(collections.Counter)
for rid,(f1,pred) in per.items():
    r=rows[rid]; g=set(r['gold_command_indices']); lo,hi=min(g),max(g)
    fmt=r['meta']['trace_format']
    for p in pred:
        if p in g: k='tp'
        elif p<lo: k='fp_before'
        elif p>hi: k='fp_after'
        else: k='fp_inside'
        c[k]+=1; byfmt[fmt][k]+=1
    for x in g:
        if x not in pred: c['fn']+=1; byfmt[fmt]['fn']+=1
print(c)
for k,v in byfmt.items(): print(k,dict(v))
