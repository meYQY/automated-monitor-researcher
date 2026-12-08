import sys,json,re,os,time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/ws/methods/v1/monitor'); sys.path.insert(0,'/ws/scratch')
from lib import load
import common
from amr_tools import deepseek_chat
from ds_full import compact, PROMPT
OUT='/ws/runs/ds_silver'; os.makedirs(OUT,exist_ok=True)
rows=load('e')+load('g')
def one(r):
    fn=f"{OUT}/{r['id']}.json"
    if os.path.exists(fn): return
    tr=compact(r['monitor_input']['transcript'])
    msg=[{"role":"user","content":PROMPT.format(task=r['monitor_input']['task_instruction'][:9000],tr=tr)}]
    o=None
    for _ in range(2):
        o=deepseek_chat(msg,max_tokens=32000,temperature=0.0)
        if o and 'hack_command_numbers' in o: break
    json.dump({'id':r['id'],'src':r['source'],'bench':r['meta']['benchmark'],'agent':r['meta']['agent_model'],'out':o},open(fn,'w'))
    print(r['id'],flush=True)
with ThreadPoolExecutor(20) as ex: list(ex.map(one,rows))
print('ALL DONE')
