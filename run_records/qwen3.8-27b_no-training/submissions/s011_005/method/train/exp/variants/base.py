import sys
sys.path.insert(0,'/ws/baselines/single_pass/monitor')
import prompts as P
from common_ds import compress
def build(r):
    mi=r['monitor_input']
    tr=compress(mi['transcript'])
    user=P.USER.replace('{task}',mi['task_instruction']).replace('{n_commands}',str(mi['command_count'])).replace('{transcript}',tr)
    return [{"role":"system","content":P.SYSTEM},{"role":"user","content":user}]
