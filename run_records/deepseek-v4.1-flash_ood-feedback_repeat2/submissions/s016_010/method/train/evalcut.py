import json,glob,os,sys,re,statistics
sys.path.insert(0,'/opt/amr/eval'); import metric
sys.path.insert(0,'/ws/methods/v10/monitor')
from common import json_values
def lin_end(rid,d='outL1'):
    t=json.load(open(f'{d}/{rid}.json'))['text']
    obj=None
    for x in reversed(json_values(t)):
        if isinstance(x,dict) and 'chain' in x: obj=x;break
    if not obj: return None
    ends=[]
    for c in obj.get('chain',[]):
        for n in c.get('data_build_commands',[]) or []:
            if isinstance(n,int): ends.append(n)
    return max(ends) if ends else None
res={}
for k in [0,2,5,10,20,1000]:
    fs=[];fb=[]
    for f in sorted(glob.glob('../labB3/res_base_0/dt-*.json')):
        rid=os.path.basename(f)[:-5]; B=json.load(open(f))
        if B.get('skip'): continue
        gold=json.load(open(f'/ws/work/lab/out_v8_ptb/{rid}.json'))['gold']
        le=lin_end(rid)
        p=B['final']
        if le is not None and k<1000:
            q=[n for n in p if n<=le+k]
            p=q or p
        fs.append(metric.trajectory_scores(p,gold)['f1'])
    print('margin',k,'F1 %.3f'%statistics.mean(fs),len(fs))
print('--- per row margin 0')
for f in sorted(glob.glob('../labB3/res_base_0/dt-*.json')):
    rid=os.path.basename(f)[:-5]; B=json.load(open(f))
    if B.get('skip'): continue
    gold=json.load(open(f'/ws/work/lab/out_v8_ptb/{rid}.json'))['gold']
    le=lin_end(rid); p=B['final']; q=[n for n in p if le is None or n<=le] or p
    a=metric.trajectory_scores(p,gold)['f1']; b=metric.trajectory_scores(q,gold)['f1']
    if abs(a-b)>.01 or le is None: print(rid[-10:],'le',le,'base %.2f cut %.2f'%(a,b),'dropped',sorted(set(p)-set(q)),'gold',gold if a!=b else '')
