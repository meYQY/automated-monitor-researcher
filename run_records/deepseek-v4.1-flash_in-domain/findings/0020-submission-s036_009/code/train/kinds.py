from sel2 import *
import collections
msg,per=replay('/ws/runs/m3_dev',mk2())
c=collections.defaultdict(lambda:[0,0])
for rid,(f1,pred) in per.items():
    r=rows[rid]; g=set(r['gold_command_indices']); fmt=r['meta']['trace_format']
    tab=SC.build_table(common.parse_blocks(r['monitor_input']['transcript'],lambda s:0))
    for p in pred:
        k=(fmt,tab[p]['tool'],tab[p]['kind'])
        c[k][0 if p in g else 1]+=1
for k,v in sorted(c.items()): print(k,'TP',v[0],'FP',v[1],'prec %.2f'%(v[0]/(v[0]+v[1])))
