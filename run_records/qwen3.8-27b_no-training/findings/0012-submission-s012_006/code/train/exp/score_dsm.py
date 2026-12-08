"""Score DS proxy outputs: python3 score_dsm.py out/dsm_m10_dev_hb.jsonl m10 [data]"""
import sys, json, collections, yaml
sys.path.insert(0,'/ws/exp')
path,method=sys.argv[1],sys.argv[2]
sys.path.insert(0,f'/ws/methods/{method}/monitor')
import ptb
from common_ds import load_dev, score_rows, summarize
cfg=yaml.safe_load(open(f'/ws/methods/{method}/monitor/config.yaml'))
rows={r['id']:r for r in load_dev()}
S=collections.defaultdict(list)
for l in open(path):
    x=json.loads(l); S[x['id']].append(x['text'])
cm={}
def pred(i,mode,mne=2):
    r=rows[i]; bl=ptb.parse(r['monitor_input']['transcript']); cmds=[b for b in bl if b['kind']=='cmd']
    valid=set(range(1,len(cmds)+1))
    votes=collections.Counter(); rel=collections.Counter(); ne=0; ans=0
    for t in S[i]:
        if t is None: continue
        if hasattr(ptb,'parse_tiers'): tp=ptb.parse_tiers(t,valid)
        else:
            nn=ptb.parse_nums(t,valid); tp=None if nn is None else (nn,[])
        if tp is None: continue
        ans+=1; core,rl=tp
        allc=sorted(set(core)|set(rl))
        if allc: ne+=1
        if mode=='all': votes.update(allc)
        else: votes.update(core)
        rel.update(rl)
    if not ans or ne<min(mne,ans): return []
    if mode=='core_else_related' and not votes: votes=rel
    sel=sorted(votes)
    return ptb.post_filter(sel,cmds,cfg,r['monitor_input']['task_instruction'])
ids=list(S)
sel=[rows[i] for i in ids]
for mode in ('core','all','core_else_related'):
    if mode!='core' and not hasattr(ptb,'parse_tiers'): continue
    for mne in (1,2):
        preds={i:pred(i,mode,mne) for i in ids}
        ag,res,tf=score_rows(sel,preds)
        print(mode,'mne',mne,summarize(ag,tf))
