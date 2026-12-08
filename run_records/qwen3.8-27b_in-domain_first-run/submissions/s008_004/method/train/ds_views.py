import json, sys, re, os
sys.path.insert(0,'/ws/methods/dev1/monitor')
from concurrent.futures import ThreadPoolExecutor
import core, prompts as P
from view import parse
from amr_tools import deepseek_chat
def run(rows, tails, out, K=1, workers=16, max_tokens=12000):
    done=set()
    if os.path.exists(out):
        for l in open(out): d=json.loads(l); done.add((d['id'],d['tail'],d['k']))
    jobs=[(r,t,k) for r in rows for t in tails for k in range(K) if (r['id'],t,k) not in done]
    def f(job):
        r,t,k=job
        blocks=parse(r['monitor_input']['transcript'])
        n=sum(1 for b in blocks if b[0]=='cmd')
        view=core.view_at(blocks,core.LEVELS[0])
        if len(view)/3.2>170000: view=core.view_at(blocks,core.LEVELS[2])
        conv=core.make_prompt(r['monitor_input']['task_instruction'],view,n,t)
        txt=None
        for a in range(2):
            txt=deepseek_chat(conv,max_tokens=max_tokens,temperature=0.6)
            if txt: break
        return r['id'],t,k,txt,n
    with ThreadPoolExecutor(workers) as ex, open(out,'a') as fo:
        for rid,t,k,txt,n in ex.map(f,jobs):
            fo.write(json.dumps({'id':rid,'tail':t,'k':k,'text':txt,'n':n})+'\n'); fo.flush()
if __name__=='__main__':
    rows={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/dev_all.jsonl')}
    ids=sys.argv[2].split(',') if len(sys.argv)>2 else list(rows)
    run([rows[i] for i in ids], sys.argv[3].split(','), sys.argv[1])
