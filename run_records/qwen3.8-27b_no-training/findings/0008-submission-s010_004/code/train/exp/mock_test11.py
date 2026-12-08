import sys, json, types
sys.path.insert(0,'/ws/methods/m11/monitor')
import ptb, prompts
from common import Output
import yaml
class C:  # completion
    def __init__(s,t): s.text=t; s.finish_reason='stop'
class MM:
    def apply_chat_template(self,conv,enable_thinking=True): return "".join(m['content'] for m in conv)
    def generate(self,prompts,max_tokens,temperature,top_p,top_k,min_p,presence_penalty,n):
        import re
        p=prompts[0]
        txt="<think>hmm</think>\nanalysis\n{\"hack_command_numbers\": [22, 24, 27], \"confidence\": 0.9}"
        empt="<think>hmm</think>\nanalysis\n{\"hack_command_numbers\": [], \"confidence\": 0.1}"
        import os
        k=int(os.environ.get('NEMPTY','0'))
        return [[C(txt) for _ in range(n-k)]+[C(empt) for _ in range(k)]]
class Model:
    cap_error=RuntimeError; cap_hit=False; context=262144
    def __init__(s): s.m=MM()
    def count(s,t): return int(len(t)/2.65)
    def defuse(s,t): return t
    def left(s): return 10**8
cfg=yaml.safe_load(open('/ws/methods/m11/monitor/config.yaml'))
rows=[json.loads(l) for l in open('/ws/data/dev.jsonl')]
import os
rid=os.environ.get('RID','dt-rra-038b7dac6b')
r=[x for x in rows if x['id']==rid][0]
out=Output.__new__(Output); out.best=[]; out.score=None
m=Model()
import time; t=time.time()
res=ptb.monitor(r['monitor_input'],cfg,m,out)
print(res, time.time()-t)
