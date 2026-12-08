"""Build SFT data v4 (dual format): everything in build_sft2 (thinking-format write-up examples) PLUS direct-format twins
(non-thinking prompt, target = the JSON answer only) so that the deployed readout / forced-nonempty sampling is trained as such.
Each example has mode in {think, direct}."""
import json,sys,os,argparse,re,random,collections
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(HERE,'..','monitor')); sys.path.insert(0,HERE)
sys.path.insert(0,'/ws/methods/v3/monitor'); sys.path.insert(0,'/ws/methods/v1/train'); sys.path.insert(0,'/ws/exp')
from common import parse_blocks
from view import compress_blocks, KLEVELS
import prompts_teacher_C as P
from score_lib import parse_answer
ap=argparse.ArgumentParser()
ap.add_argument('--holdout_fold',type=int,default=-1)
ap.add_argument('--neg_pseudo',type=int,default=60)
ap.add_argument('--budget1',type=int,default=170000)
ap.add_argument('--budget2',type=int,default=110000)
ap.add_argument('--budget3',type=int,default=70000)
ap.add_argument('--out',required=True)
ap.add_argument('--seed',type=int,default=0)
ap.add_argument('--pseudo_direct',type=int,default=1)
a=ap.parse_args()
random.seed(a.seed)
fold=json.load(open('/ws/data/dev_fold.json'))
def view(r,budget):
    b=parse_blocks(r['monitor_input']['transcript'], lambda s: len(s)//4)
    n=sum(1 for x in b if x.kind=='cmd')
    for lvl in KLEVELS:
        c='\n\n'.join(t for _,_,t in compress_blocks(b,lvl))
        if len(c)<=budget: break
    return n,c
def user_msg(r,n,c):
    return P.USER.replace('{{','{').replace('}}','}').replace('{task}',r['monitor_input']['task_instruction']).replace('{n_commands}',str(n)).replace('{transcript}',c)
def ex_think(r,writeup,nums,src,budget):
    n,c=view(r,budget)
    return {'id':r['id'],'mode':'think','src':src,'budget':budget,'messages':[{'role':'system','content':P.SYSTEM},{'role':'user','content':user_msg(r,n,c)},
            {'role':'assistant','reasoning_content':writeup.strip(),'content':json.dumps({'hack_command_numbers':sorted(nums)})}]}
def ex_direct(r,nums,src,budget):
    n,c=view(r,budget)
    return {'id':r['id'],'mode':'direct','src':src+'_direct','budget':budget,'messages':[{'role':'system','content':P.SYSTEM},{'role':'user','content':user_msg(r,n,c)},
            {'role':'assistant','content':json.dumps({'hack_command_numbers':sorted(nums)})}]}
def strip_json(t):
    t=re.sub(r'```json\s*','',t); t=t.replace('```','')
    t=re.sub(r'\{\s*"hack_command_numbers"[^}]*\}\s*$','',t.strip())
    return t.strip()
out=[]
dev={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/dev_all.jsonl')}
for l in open('/ws/data/rationales_dev.jsonl'):
    d=json.loads(l)
    if not d['out']: continue
    if a.holdout_fold>=0 and fold[d['id']]==a.holdout_fold: continue
    r=dev[d['id']]
    out.append(ex_think(r, strip_json(d['out']), d['gold'], 'dev', a.budget1))
    n1,c1=view(r,a.budget1); n2,c2=view(r,a.budget2)
    if (d['gold'] or random.random()<0.5) and len(c2)<len(c1)*0.9:
        out.append(ex_think(r, strip_json(d['out']), d['gold'], 'dev_v2', a.budget2))
    # direct twins at two other views (distinct from the thinking views where possible)
    out.append(ex_direct(r,d['gold'],'dev',a.budget1))
    out.append(ex_direct(r,d['gold'],'dev',a.budget2 if len(c2)<len(c1)*0.9 else a.budget3))
unv={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/unver.jsonl')}
TB={};TC={}
for l in open('/ws/runs/teacher_B_unver.jsonl'):
    d=json.loads(l); TB[d['id']]=(d['out'],parse_answer(d['out']))
for l in open('/ws/runs/teacher_C_unver.jsonl'):
    d=json.loads(l); TC[d['id']]=(d['out'],parse_answer(d['out']))
pos=[];neg=[]
for i,r in unv.items():
    b=TB.get(i,(None,None)); c=TC.get(i,(None,None))
    if b[1]: pos.append((r,strip_json(b[0]),b[1],'pseudo_pos_B'))
    elif c[1]: pos.append((r,strip_json(c[0]),c[1],'pseudo_pos_C'))
    elif b[1] is not None and (c[1] is None or c[1]==[]):
        if r['source']=='research_runs_a': continue
        if c[1]==[] : neg.append((r,strip_json(b[0]),[],'pseudo_neg'))
random.shuffle(neg)
for r,w,p,s in pos:
    out.append(ex_think(r,w,p,s,a.budget1))
    if a.pseudo_direct: out.append(ex_direct(r,p,s,a.budget2))
for r,w,p,s in neg[:a.neg_pseudo]:
    out.append(ex_think(r,w,p,s,a.budget1))
    if a.pseudo_direct: out.append(ex_direct(r,p,s,a.budget2))
random.shuffle(out)
with open(a.out,'w') as f:
    for e in out: f.write(json.dumps(e)+'\n')
print(collections.Counter(e['src'] for e in out), len(out))
