import json, time, sys
sys.path.insert(0,'/ws/baselines/single_pass/monitor')
import prompts as P
from amr_tools import deepseek_chat
rows=[json.loads(l) for l in open('/ws/data/dev.jsonl')]
r=[x for x in rows if x['id']=='dt-rrf-0670bbe919'][0]
mi=r['monitor_input']
user=P.USER.replace('{task}',mi['task_instruction']).replace('{n_commands}',str(mi['command_count'])).replace('{transcript}',mi['transcript'])
print(len(user)/4)
t=time.time()
out=deepseek_chat([{"role":"system","content":P.SYSTEM},{"role":"user","content":user}],max_tokens=16000,temperature=0.6)
print(time.time()-t)
print(out)
print('gold',r['gold_command_indices'])
