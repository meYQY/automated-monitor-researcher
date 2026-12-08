from sel2 import *
msg,per=replay('/ws/runs/m3_dev',mk2())
print(msg)
import numpy as np
for rid,(f1,pred) in sorted(per.items(), key=lambda x:x[1][0]):
    r=rows[rid]; g=sorted(r['gold_command_indices'])
    print(rid[-6:], r['source'][-1], r['meta']['trace_format'], r['meta']['agent_model'][:16], 'tok',r['meta']['approx_tokens']//1000,'k', 'ncmd',r['monitor_input']['command_count'], f'f1={f1:.2f}', 'gold',g[:12], 'pred',pred[:12])
