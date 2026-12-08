"""In-process dev runner with direct RPC. usage: labrun.py MONITOR_DIR OUTDIR NROWS IDS [--set k=v ...]"""
import sys, json, os, time, threading, importlib
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/ws/work/tools'); sys.path.insert(0,'/opt/amr/eval'); sys.path.insert(0,'/ws')
mdir, outdir, nrows, idsf = sys.argv[1:5]
sets=[]
a=sys.argv[5:]
while a:
    if a[0]=='--set': sets.append(a[1]); a=a[2:]
    else: a=a[1:]
sys.path.insert(0,mdir)
import yaml, amr_model
import metric
from show import load_row
from amr_tools.rpc import submit, await_response
import common, run as R
os.makedirs(outdir,exist_ok=True)
tokm=amr_model.Model(socket='/tmp/none-sock')
TLOCK=threading.Lock()
class DevClient:
    def __init__(self,cap):
        self.cap=cap; self.u={'prompt_tokens':0,'completion_tokens':0,'total':0,'n_calls':0}; self.l=threading.Lock()
    @property
    def tokenizer(self): return tokm.tokenizer
    def count_tokens(self,t):
        with TLOCK: return tokm.count_tokens(t)
    def usage(self): return dict(self.u,cap=self.cap)
    def chat(self,convs,enable_thinking=False,max_tokens=None,logprobs=None,**kw):
        out=[]
        for conv in convs:
            with TLOCK: p=len(tokm.tokenizer(tokm.apply_chat_template(conv,enable_thinking),add_special_tokens=False)['input_ids'])
            mt=int(max_tokens or 32768)
            with self.l:
                if self.cap is not None:
                    mt=min(mt,self.cap-self.u['total']-p)
                    if mt<1: raise amr_model.TokenCapExceeded('cap')
                self.u['total']+=p   # reserve prompt
            resp=await_response(submit({'messages':conv,'max_tokens':mt}))
            if resp.get('error'): raise amr_model.ModelError(str(resp['error']))
            c=resp['choices'][0]; msg=c.get('message') or {}
            text,th=msg.get('content') or '',msg.get('reasoning_content') or ''
            with TLOCK: nc=len(tokm.tokenizer(th+text,add_special_tokens=False)['input_ids'])
            with self.l:
                self.u['prompt_tokens']+=p; self.u['completion_tokens']+=nc; self.u['total']+=nc; self.u['n_calls']+=1
            out.append(amr_model.ChatResult(text,th,c.get('finish_reason'),th+text,amr_model.Completion(text,None,c.get('finish_reason'),None)))
        return out
class DummyOut:
    def __init__(self): self.best=[]; self.dbg={}
def go(rid):
    f=f'{outdir}/{rid}.json'
    if os.path.exists(f): return
    rec=load_row(rid)
    cfg=yaml.safe_load(open(f'{mdir}/config.yaml'))
    for kv in sets:
        key,val=kv.split('=',1); *path,last=key.split('.'); d=cfg
        for k in path: d=d.setdefault(k,{})
        d[last]=yaml.safe_load(val)
    cfg['wall_cap_s']=1800
    n_tok=tokm.count_tokens(rec['monitor_input']['transcript'])
    cap=max(500000,8*n_tok)
    cl=DevClient(cap)
    model=common.Model(cfg,client=cl)
    inp={k:model.defuse(v) if isinstance(v,str) else v for k,v in {'task_instruction':rec['monitor_input']['task_instruction'],'transcript':rec['monitor_input']['transcript']}.items()}
    import io, contextlib
    err=io.StringIO()
    t0=time.time(); pred=None; e=None; do=DummyOut()
    import logging
    logs=[]
    orig=common.log
    try:
        do=DummyOut(); pred=R.monitor(inp,cfg,model,do)
    except BaseException as ex:
        import traceback; e=traceback.format_exc()
    res={'id':rid,'label':rec['label'],'gold':rec['gold_command_indices'],'command_count':rec['monitor_input']['command_count'],
         'pred':sorted(set(pred)) if pred is not None else None,'error':e,'seconds':time.time()-t0,'usage':cl.usage(),'transcript_tokens':n_tok,'stderr':'','stdout':'','dbg':getattr(do,'dbg',None)}
    json.dump(res,open(f,'w'))
    print('done',rid,res['pred'],f"{res['seconds']:.0f}s",res['usage']['total'],flush=True)
ids=[l.strip() for l in open(idsf) if l.strip()]
with ThreadPoolExecutor(int(nrows)) as ex: list(ex.map(go,ids))
