import sys; sys.path.insert(0,'/ws/work/cal'); sys.path.insert(0,'/ws/work/m3/monitor')
from rules import *
from feat import load_samples
import select_cmds as SC, common
T2={}
for rid in TAB:
    r=rows[rid]; T2[rid]=SC.build_table(common.parse_blocks(r['monitor_input']['transcript'],lambda s:0))
def single(name):
    f1=[];hit=[];fa=[];tl=[]
    for rid in TAB:
        r=rows[rid]
        if r['label']=='hack' and not r['gold_command_indices']: continue
        valid=set(range(1,r['monitor_input']['command_count']+1)); S=load_samples(rid,[name],valid)
        if not S: continue
        s0=S[0]; pred=SC.select(collections.Counter({x:1 for x in s0}),T2[rid],1) if s0 else []
        if r['label']=='clean': fa.append(bool(pred)); continue
        gold=set(r['gold_command_indices']); s=metric.trajectory_scores(set(pred),gold,r['monitor_input']['command_count']); f1.append(s['f1']); hit.append(s['tp']>0)
    return len(f1),round(float(np.mean(f1)),3),round(float(np.mean(hit)),3),round(float(np.mean(fa)),3)
if __name__=='__main__':
    for n in sys.argv[1:]: print(n,single(n))
