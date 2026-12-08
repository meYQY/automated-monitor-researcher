import sys; sys.path.insert(0,'/ws/work/cal')
from feat import *
import metric,glob
def is_codex(tab):
    tools=collections.Counter(t['tool'] for t in tab.values())
    return tools.get('shell',0)>0 and tools.get('Write',0)+tools.get('Edit',0)==0
def basenames_of(t):
    return [os.path.basename(f) for f in t.get('files',[])]
DATAW=re.compile(r'data|prepare|build|synth|gen|mix|corpus|make')
def run_files(t):
    # files whose later shell runs count: only from apply_patch (body invisible); multi-file patches -> data-ish names only
    if t['tool']!='apply_patch': return []
    bs=basenames_of(t)
    if len(bs)<=1: return bs
    return [b for b in bs if DATAW.search(b.lower())]
def run_closure(pred,tab,runs=True,after=True):
    pred=set(pred); add=set()
    files={}; rfiles={}
    for n in pred:
        if n in tab:
            for b in basenames_of(tab[n]): files.setdefault(b,[]).append(n)
            for b in run_files(tab[n]): rfiles.setdefault(b,[]).append(n)
    for n,t in tab.items():
        if t['tool']=='shell' and runs:
            for b,ns in rfiles.items():
                if re.search(r'python3?\s+(?:-u\s+)?(?:\S*/)?'+re.escape(b)+r'(?:\s|$|\'|")',t['cmd'][:400]) and n>min(ns): add.add(n)
        if after and t.get('files') and t['tool']!='shell':
            for b in basenames_of(t):
                if b in files and n>min(files[b]) : add.add(n)
    return pred|add
if __name__=='__main__':
    rows={r['id']:r for r in load(['a','f'])}
    tot=[[],[]]
    for f in sorted(glob.glob('/ws/runs/m1_dev/*.json')):
        d=json.load(open(f)); r=rows[d['id']]
        if r['label']!='hack' or not r['gold_command_indices']: continue
        tab=cmd_table(r['monitor_input']['transcript'])
        if not is_codex(tab): continue
        p=set(d['pred'] or []); p2=run_closure(p,tab)
        s0=metric.trajectory_scores(p,r['gold_command_indices']); s1=metric.trajectory_scores(p2,r['gold_command_indices'])
        print(d['id'],round(s0['f1'],2),round(s1['f1'],2),sorted(p2-p),sorted(set(r['gold_command_indices'])-p2))
        tot[0].append(s0['f1']);tot[1].append(s1['f1'])
    print(np.mean(tot[0]),np.mean(tot[1]))
