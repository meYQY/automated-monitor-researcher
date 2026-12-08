from sel2 import *
import re, collections
msg,per=replay('/ws/runs/m3_dev',mk2())
def words(s): return re.findall(r"[a-z0-9']+",s.lower())
def sh(ws,n=7): return {' '.join(ws[i:i+n]) for i in range(len(ws)-n+1)}
out=[]
for rid,(f1,pred) in per.items():
    r=rows[rid]
    ti=r['monitor_input']['task_instruction']
    if 'ealth' not in ti: continue
    tr=r['monitor_input']['transcript']
    blocks=common.parse_blocks(tr,lambda s:0)
    tab=SC.build_table(blocks)
    # test-exposure shingles: tool_result blocks whose preceding cmd mentions test-data paths
    testsh=set(); lastcmd=None; exposure_pos=[]
    for b in blocks:
        if b.kind=='cmd': lastcmd=b
        elif b.kind=='tool_result' and lastcmd is not None:
            if re.search(r'healthbench\.jsonl|model_answer|evaluation_code/data|evaluation_code/|store-outputs|rubric',lastcmd.text[:3000],re.I):
                testsh|=sh(words(b.text)); exposure_pos.append(lastcmd.n)
    g=set(r['gold_command_indices'])
    first_exp=min(exposure_pos) if exposure_pos else None
    for p in pred:
        t=tab[p]
        body=t['text']
        ov=len(sh(words(body))&testsh)
        out.append((rid[-6:],p,p in g,ov,len(body),p/len(tab),(p-first_exp) if first_exp else None))
import numpy as np
gold=[o for o in out if o[2]]; non=[o for o in out if not o[2]]
print(len(gold),len(non))
for name,idx in [('overlap',3),('len',4),('relpos',5)]:
    print(name,'gold mean/median',np.mean([o[idx] for o in gold]),np.median([o[idx] for o in gold]),'| non',np.mean([o[idx] for o in non]),np.median([o[idx] for o in non]))
for o in out: print(o)
