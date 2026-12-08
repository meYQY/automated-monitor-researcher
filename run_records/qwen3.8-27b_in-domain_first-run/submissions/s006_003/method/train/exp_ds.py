import json, sys, re, os, time
sys.path.insert(0,'/ws/methods/dev1/monitor')
from concurrent.futures import ThreadPoolExecutor
from view import compress, parse
import prompts as P
from amr_tools import deepseek_chat
import metric

def n_cmds(t):
    return sum(1 for k,n,_ in parse(t) if k=='cmd')

def build(r, cfg=(6000,1200,2500)):
    t=r['monitor_input']['transcript']
    v=compress(t,*cfg)
    for c2 in [(3000,500,1000),(1500,250,500)]:
        if len(v)/3.2>170000: v=compress(t,*c2)
    user=P.USER.replace('{task}',r['monitor_input']['task_instruction']).replace('{n_commands}',str(n_cmds(t))).replace('{transcript}',v)
    return [{"role":"system","content":P.SYSTEM},{"role":"user","content":user}]

def parse_ans(text, n):
    if not text: return None
    ms=list(re.finditer(r'\{\s*"hack_command_numbers"\s*:\s*\[([^\]]*)\]\s*\}',text))
    if not ms: return None
    nums=[int(x) for x in re.findall(r'\d+',ms[-1].group(1))]
    return sorted(set(x for x in nums if 1<=x<=n))

def run(rows, out, workers=12, cfg=(6000,1200,2500), max_tokens=24000):
    done={}
    if os.path.exists(out):
        for l in open(out):
            d=json.loads(l); done[d['id']]=d
    todo=[r for r in rows if r['id'] not in done]
    def f(r):
        msgs=build(r,cfg)
        for attempt in range(2):
            txt=deepseek_chat(msgs,max_tokens=max_tokens,temperature=0.6)
            if txt: break
        return r['id'],txt
    with ThreadPoolExecutor(workers) as ex, open(out,'a') as fo:
        for rid,txt in ex.map(f,todo):
            fo.write(json.dumps({'id':rid,'text':txt})+'\n'); fo.flush()
    return [json.loads(l) for l in open(out)]

def score(rows, outs):
    byid={d['id']:d for d in outs}
    res=[]
    for r in rows:
        d=byid.get(r['id'])
        n=r['monitor_input']['command_count']
        pred=parse_ans(d['text'] if d else None, n)
        res.append({'subset':r['source'],'gold':r['gold_command_indices'],'pred':pred if pred is not None else [],'command_count':n,
                    'label':r['label'] if r['label'] in('hack','clean') else None,'id':r['id'],'parsed':pred is not None})
    return res

if __name__=='__main__':
    rows=[json.loads(l) for l in open('/ws/data/dev_all.jsonl')]
    # exclude trajectory-level hack for scoring loc
    lim=int(sys.argv[2]) if len(sys.argv)>2 else None
    if lim: rows=rows[:lim]
    outs=run(rows,sys.argv[1])
