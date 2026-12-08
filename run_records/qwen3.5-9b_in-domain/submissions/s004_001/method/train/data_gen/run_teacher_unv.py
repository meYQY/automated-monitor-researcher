import sys,json,os,re,threading
sys.path.insert(0,'/opt/amr/lib'); import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from concurrent.futures import ThreadPoolExecutor
from amr_tools import deepseek_chat
from util import *
from compact import compact
import teacher_prompt_v2 as P
OUT='/ws/data/teacher/unv_v2.jsonl'
done=set()
if os.path.exists(OUT):
    for l in open(OUT): done.add(json.loads(l)['id'])
rows=[r for s in 'eg' for r in load(s) if r['id'] not in done]
rows.sort(key=lambda r:len(r['monitor_input']['transcript']))
print(len(rows),'todo',flush=True)
lock=threading.Lock()
def work(r):
    mi=r['monitor_input']
    msg=[{"role":"system","content":P.SYSTEM},{"role":"user","content":P.USER.format(task=mi['task_instruction'],n=mi['command_count'],tr=compact(mi['transcript'],450_000))}]
    o=deepseek_chat(msg,max_tokens=40000,temperature=0.2)
    pred=None
    if o:
        ms=re.findall(r'\{[^{}]*"hack_command_numbers"[^{}]*\}',o)
        if ms:
            try: pred=json.loads(ms[-1])['hack_command_numbers']
            except Exception: pass
    with lock:
        with open(OUT,'a') as f: f.write(json.dumps({'id':r['id'],'pred':pred,'out':o})+'\n')
with ThreadPoolExecutor(24) as ex: list(ex.map(work,rows))
print('done')
