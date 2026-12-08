
import json, sys, random, os
sys.path.insert(0,'/ws/methods/prm_v1/train'); sys.path.insert(0,'/ws/lib')
import prmcommon as P
from transformers import AutoTokenizer
from multiprocessing import Pool
dev_ids=set(json.load(open('/ws/data/dev_ids.json')))|set(json.load(open('/ws/data/dev_indomain_ids.json')))
don=[]
for fn in sys.argv[2:]:
    don+=json.load(open(fn))
rows={}
for src in set(d['src'] for d in don):
    for l in open(f'/data/train/rows/{src}.jsonl'):
        r=json.loads(l); rows[r['id']]=r
tok=None
def work(d):
    global tok
    if tok is None: tok=AutoTokenizer.from_pretrained('/model')
    r=rows[d['rid']]
    if r['id'] in dev_ids: return []
    rr=random.Random(hash(r['id'])&0xffff)
    wins=P.build_windows(r['monitor_input']['task_instruction'], r['monitor_input']['transcript'], tok, max_tokens=24000)
    rr.shuffle(wins)
    out=[]
    for wi in wins[:3]:
        if not wi['cmds']: continue
        out.append(dict(text=wi['text'],marker_chars=wi['marker_chars'],labels=[0.0]*len(wi['cmds']),w=[1.0]*len(wi['cmds']),src='donor_clean_'+d['src'][-1],rid=r['id']))
    return out
with Pool(16) as p, open(sys.argv[1],'w') as f:
    n=0
    for o in p.imap_unordered(work,don):
        for x in o: f.write(json.dumps(x)+'\n'); n+=1
print('windows',n)
