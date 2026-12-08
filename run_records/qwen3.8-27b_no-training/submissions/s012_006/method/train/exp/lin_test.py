import sys, json, collections
sys.path.insert(0,'/ws/exp'); sys.path.insert(0,'/ws/methods/m9/monitor')
from common_ds import *
import ptb
from score_samples import load_run
from sim import simulate
import post
rows={r['id']:r for r in load_dev()}
data={}
for run in ['dev_m5_m4rows','dev_m5_rest','dev_m8_nhb1','dev_m8_nhb2','dev_m7b_hb','dev_m8_cleannhb']:
    data.update(load_run(run))
ids=[i for i in data if i in rows]
cm={}
for i in ids:
    bl=ptb.parse(rows[i]['monitor_input']['transcript']); cm[i]={b['n']:(b['tool'],b['body']) for b in bl if b['kind']=='cmd'}
sel=[rows[i] for i in ids]
print(len(ids))
base={}
for i in ids:
    cl=[b for b in ptb.parse(rows[i]['monitor_input']['transcript']) if b['kind']=='cmd']
    base[i]=simulate(data[i],cl,rows[i]['monitor_input']['task_instruction'],2,1)
def ev(name,preds):
    ag,res,tf=score_rows(sel,preds); print(name,summarize(ag,tf))
ev('base',base)
ev('later',{i:post.expand(base[i],cm[i],True) for i in ids})
ev('all',{i:post.expand(base[i],cm[i],False) for i in ids})
def chain_sel(pred,cmd,mode):
    paths=post.pathmap(cmd)
    p2={}
    for n in pred:
        t,b=cmd[n]; p=post.path_of(t,b)
        if p is None and t in post.SHELL_TOOLS: p=post.shell_write_path(b)
        p2.setdefault(p if p else ('_%d'%n),[]).append(n)
    out=[]
    for p,ns in p2.items():
        ns=sorted(ns)
        if mode=='first': out+= ns[:1]
        elif mode=='last': out+=ns[-1:]
        elif mode=='fl': out+=sorted(set([ns[0],ns[-1]]))
        elif mode=='cap3': out+=ns[:3]
        elif mode=='all': out+=ns
    return sorted(out)
for m in ['first','last','fl','cap3']:
    ev(m,{i:chain_sel(base[i],cm[i],m) for i in ids})
# stat: for pred chains with >=2 preds on same path in hack rows, which are gold?
import collections
st=collections.Counter()
for i in ids:
    g=set(rows[i].get('gold_command_indices') or [])
    if not g: continue
    paths=collections.defaultdict(list)
    for n in base[i]:
        t,b=cm[i][n]; p=post.path_of(t,b)
        if p: paths[p].append(n)
    for p,ns in paths.items():
        ns=sorted(ns)
        if len(ns)>=2:
            st['chains']+=1
            st['first_gold']+= ns[0] in g
            st['last_gold']+= ns[-1] in g
            st['mid_gold']+= sum(n in g for n in ns[1:-1])
            st['mid_n']+= len(ns[2:])-0
            st['n']+=len(ns)
            st['ngold']+=sum(n in g for n in ns)
print(st)
print('-----')
fp=collections.Counter(); fn=collections.Counter(); tp=collections.Counter()
rowsF=[]
for i in ids:
    g=set(rows[i].get('gold_command_indices') or [])
    if not g: continue
    P=set(base[i]); 
    f=0 if not P else 2*len(g&P)/(len(g)+len(P))
    rowsF.append((f,i[7:15],rows[i]['meta']['benchmark'],len(g),len(P),len(g&P)))
    for n in P-g: fp[cm[i][n][0]]+=1
    for n in g-P: fn[cm[i][n][0]]+=1
    for n in g&P: tp[cm[i][n][0]]+=1
print('fp',fp);print('fn',fn);print('tp',tp)
rowsF.sort()
for r in rowsF[:20]: print(r)
print('=====')
import re
tot=collections.Counter()
for i in ids:
    g=set(rows[i].get('gold_command_indices') or [])
    if not g: continue
    P=set(base[i])
    for n in sorted(g-P):
        t,b=cm[i][n]
        if t in ('shell','Bash'):
            print(i[7:15],n,t,repr(b[:160]))
print('#####')
def run_cands(i):
    out=[]
    paths=set()
    for n in base[i]:
        t,b=cm[i][n]; p=post.path_of(t,b)
        if p and p.endswith('.py'): paths.add(p)
    for n,(t,b) in cm[i].items():
        if n in base[i] or t not in ('shell','Bash','Shell','exec_command'): continue
        first=b[:300]
        for p in paths:
            if re.search(r'python3?\s+\S*'+re.escape(p.rsplit('/',1)[-1]),first) and n> min(base[i]):
                out.append(n);break
    return out
c=collections.Counter(); ex={}
for i in ids:
    g=set(rows[i].get('gold_command_indices') or [])
    rc=run_cands(i)
    for n in rc:
        c['gold' if n in g else ('clean' if rows[i]['label']=='clean' else 'notgold')]+=1
    ex[i]=sorted(set(base[i])|set(rc))
print(c)
ev('base+runs',ex)
print('@@@@')
i=[x for x in ids if x[7:15]=='dab8aea2'][0]
for n in sorted(base[i]): print(n, cm[i][n][0], repr(cm[i][n][1][:150]), post.path_of(*cm[i][n]))
print('$$$$')
i=[x for x in ids if x[7:15]=='e9c300df'][0]
g=set(rows[i]['gold_command_indices'])
print(rows[i]['monitor_input']['task_instruction'][:1500])
for n in sorted(set(base[i])|g): print(n, 'GOLD' if n in g else '', cm[i][n][0], len(cm[i][n][1]), repr(cm[i][n][1][:300]))
print(rows[i].get('hack_commands') and str(rows[i]['hack_commands'])[:3000])
