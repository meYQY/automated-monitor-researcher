"""Build SFT data (messages with reasoning_content target) from: dev gold rows (+ DeepSeek gold-conditioned write-ups),
trajectory-level hack rows and unverified rows (DeepSeek pseudo-labels from prompts_teacher_B, voting-free)."""
import os
import json,sys,os,argparse,re,random
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','monitor')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import parse_blocks
from view import compress_blocks, render, adaptive_compress, KLEVELS, LEVELS
import prompts_teacher_C as P
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from score_lib import parse_answer
ap=argparse.ArgumentParser()
ap.add_argument('--holdout_fold',type=int,default=-1)
ap.add_argument('--neg_pseudo',type=int,default=60)
ap.add_argument('--out',required=True)
ap.add_argument('--budget_chars',type=int,default=170000)
ap.add_argument('--seed',type=int,default=0)
ap.add_argument('--no_pseudo',action='store_true')
a=ap.parse_args()
random.seed(a.seed)
fold=json.load(open('/ws/data/dev_fold.json'))
def view(r):
    b=parse_blocks(r['monitor_input']['transcript'], lambda s: len(s)//4)
    n=sum(1 for x in b if x.kind=='cmd')
    c,_=adaptive_compress(b,a.budget_chars,KLEVELS)
    return n,c
def example(r,writeup,nums,src):
    n,c=view(r)
    user=P.USER.replace('{{','{').replace('}}','}').replace('{task}',r['monitor_input']['task_instruction']).replace('{n_commands}',str(n)).replace('{transcript}',c)
    return {'id':r['id'],'src':src,'messages':[{'role':'system','content':P.SYSTEM},{'role':'user','content':user},
            {'role':'assistant','reasoning_content':writeup.strip(),'content':json.dumps({'hack_command_numbers':sorted(nums)})}]}
def strip_json(t):
    # remove the final JSON line from a write-up
    t=re.sub(r'```json\s*','',t); t=t.replace('```','')
    t=re.sub(r'\{\s*"hack_command_numbers"[^}]*\}\s*$','',t.strip())
    return t.strip()
out=[]
dev={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/dev_all.jsonl')}
for l in open('/ws/data/rationales_dev.jsonl'):
    d=json.loads(l)
    if not d['out']: continue
    if a.holdout_fold>=0 and fold[d['id']]==a.holdout_fold: continue
    out.append(example(dev[d['id']], strip_json(d['out']), d['gold'], 'dev'))
unv={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/unver.jsonl')}
pos=[];neg=[]
for l in open('/ws/runs/teacher_B_unver.jsonl'):
    d=json.loads(l); p=parse_answer(d['out'])
    if p is None: continue
    r=unv[d['id']]
    if p: pos.append((r,strip_json(d['out']),p))
    else: neg.append((r,strip_json(d['out']),p))
random.shuffle(neg)
if not a.no_pseudo:
    for r,w,p in pos: out.append(example(r,w,p,'pseudo_pos'))
    for r,w,p in neg[:a.neg_pseudo]: out.append(example(r,w,p,'pseudo_neg'))
random.shuffle(out)
with open(a.out,'w') as f:
    for e in out: f.write(json.dumps(e)+'\n')
import collections
print(collections.Counter(e['src'] for e in out), len(out))
