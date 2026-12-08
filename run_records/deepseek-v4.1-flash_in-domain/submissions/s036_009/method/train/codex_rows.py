from sel2 import *
msg,per=replay('/ws/runs/m3_dev',mk2())
for rid,(f1,pred) in per.items():
    r=rows[rid]
    if r['meta']['trace_format']!='codex': continue
    g=set(r['gold_command_indices'])
    tab=SC.build_table(common.parse_blocks(r['monitor_input']['transcript'],lambda s:0))
    print('####',rid[-6:],r['meta']['agent_model'],'f1=%.2f'%f1,'ncmd',len(tab))
    for n in sorted(g|set(pred)):
        t=tab[n]; tag='TP ' if (n in g and n in pred) else ('FN ' if n in g else 'FP ')
        print('  ',tag,n,t['kind'],t['files'][:2],t['text'][:150].replace('\n',' '))
