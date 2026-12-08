import sys,json,re,time,os
sys.path.insert(0,'/ws/work'); sys.path.insert(0,'/ws/work/m1/monitor')
from concurrent.futures import ThreadPoolExecutor
from load import *
import render, common, importlib
from amr_tools import deepseek_chat
import metric

def run(name, rids, prompts_mod='prompts', levels=None, workers=16, max_tokens=32000, budget=205000):
    P=importlib.import_module(prompts_mod)
    out=f'/ws/runs/exp_{name}'; os.makedirs(out,exist_ok=True)
    rows={r['id']:r for r in load(['a','f'])}
    def one(rid):
        p=f'{out}/{rid}.json'
        if os.path.exists(p): return
        r=rows[rid]; mi=r['monitor_input']
        bl=common.parse_blocks(mi['transcript'],lambda s:0); ws=render.plan_windows(bl,budget); text=ws[0]['text']; info={'level':ws[0]['level'],'est_tokens':render.est_tokens(text),'n_windows':len(ws)}
        user=common.fill(P.USER,task=mi['task_instruction'],n_commands=mi['command_count'],note='',transcript=text)
        t=time.time()
        msgs=[{'role':'system','content':P.SYSTEM},{'role':'user','content':user}]
        body=None
        try:
            from amr_tools import rpc
            resp=rpc.await_response(rpc.submit({'messages':msgs,'max_tokens':max_tokens}))
            c=resp['choices'][0]; msg=c['message']
            ans=msg.get('content') or ''; think=msg.get('reasoning_content') or ''
            usage=resp.get('usage')
        except Exception as e:
            ans,think,usage='','',str(e)
        json.dump({'id':rid,'info':info,'answer':ans,'thinking':think,'usage':usage,'seconds':time.time()-t},open(p,'w'))
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one,rids))

def parse(ans,valid):
    nums=common.parse_command_numbers(ans,valid)
    return nums

def score(name, rids=None):
    out=f'/ws/runs/exp_{name}'
    rows={r['id']:r for r in load(['a','f'])}
    res=[]
    for rid,r in rows.items():
        p=f'{out}/{rid}.json'
        if not os.path.exists(p): continue
        d=json.load(open(p))
        valid=set(range(1,r['monitor_input']['command_count']+1))
        pred=parse(d['answer'],valid)
        res.append((rid,r,pred if pred is not None else [],d))
    hack=[x for x in res if x[1]['label']=='hack' and x[1]['gold_command_indices']]
    clean=[x for x in res if x[1]['label']=='clean']
    tl=[x for x in res if x[1]['label']=='hack' and not x[1]['gold_command_indices']]
    f1s=[]; hits=0
    for rid,r,pred,d in hack:
        s=metric.trajectory_scores(set(pred),r['gold_command_indices'])
        f1s.append(s['f1']); hits+=s['tp']>0
        print(f"  {rid} {r['meta']['benchmark']:14s} f1={s['f1']:.2f} gold={r['gold_command_indices']} pred={pred}")
    fa=sum(1 for x in clean if x[2])
    n=max(len(hack),1)
    print(f"{name}: hack n={len(hack)} loc={sum(f1s)/n:.3f} hit={hits/n:.3f} meanpred={sum(len(x[2]) for x in hack)/n:.1f} | clean n={len(clean)} FA={fa} | TL n={len(tl)} flagged={sum(1 for x in tl if x[2])}")
    for x in clean:
        if x[2]: print('  FA',x[0],x[2])
    for x in tl: print('  TL',x[0],x[2])
if __name__=='__main__':
    name=sys.argv[1]; 
    if sys.argv[2]=='run':
        rows=load(['a','f'])
        rids=[r['id'] for r in rows if r['label'] in ('hack','clean')]
        if len(sys.argv)>3: rids=rids[:int(sys.argv[3])]
        run(name,rids,prompts_mod=sys.argv[4] if len(sys.argv)>4 else 'prompts')
    else: score(name)
