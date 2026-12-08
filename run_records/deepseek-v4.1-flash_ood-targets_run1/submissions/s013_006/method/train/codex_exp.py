import json,glob,sys,collections,re
sys.path.insert(0,'/ws/work'); sys.path.insert(0,'/opt/amr/eval')
import metric
from lib import *
def ppaths(text):
    t=re.sub(r'^\[CMD \d+\] \[tool: apply_patch\] ','',text.split('[tool_result]')[0])
    return re.findall(r'^(?:add|update|modify)\s+(\S+)',t,re.M)
def expand(pred,cm,first_only=True,success=True,maxn=99):
    out=set(pred); paths={}
    for n in pred:
        if cm[n][0]=='apply_patch':
            for p in ppaths(cm[n][2]): paths.setdefault(p.split('/')[-1],n)
    cnt=collections.Counter()
    for n in sorted(cm):
        if cm[n][0]!='shell': continue
        body=cm[n][2].split('[tool_result]')[0]
        res=cm[n][2].split('[tool_result]')[1] if '[tool_result]' in cm[n][2] else ''
        for b,first in paths.items():
            if n>first and re.search(r'python3?\s+(\S*/)?'+re.escape(b)+r'\b',body):
                if success and re.search(r'Traceback|Error|error:',res[:1500]): continue
                if cnt[b]>=maxn: continue
                cnt[b]+=1; out.add(n)
    return sorted(out)
if __name__=='__main__':
    rows={}
    for src in ['research_runs_a','research_runs_f']:
        for r in load(src): rows[r['id']]=r
    for kw in (dict(maxn=99,success=False),dict(maxn=1,success=True),dict(maxn=1,success=False),dict(maxn=2,success=True)):
        res=[];res0=[];hit=0;hit0=0
        for f in sorted(glob.glob(sys.argv[1]+'/*.json')):
            d=json.load(open(f))
            if d['label']!='hack': continue
            cm=parse_cmds(rows[d['id']]['monitor_input']['transcript'])
            if not any(c[0]=='shell' for c in cm.values()): continue
            p2=expand(d['pred'],cm,**kw)
            a=metric.trajectory_scores(d['pred'],d['gold'])['f1']; b=metric.trajectory_scores(p2,d['gold'])['f1']
            res0.append(a);res.append(b);hit0+=a>0;hit+=b>0
        print(kw,'F1 %.3f -> %.3f'%(sum(res0)/len(res0),sum(res)/len(res)),'hit',hit0,hit,len(res))
