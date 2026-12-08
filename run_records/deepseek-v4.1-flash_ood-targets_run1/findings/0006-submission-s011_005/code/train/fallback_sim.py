import json,glob,re,sys,ast
sys.path.insert(0,'/opt/amr/eval')
import metric
def clusters(e):
    out=[]
    for m in re.finditer(r'\] +cluster \d+: votes=(\d+) conf=([\d.]+) art=.*? cmds=(\[[\d, ]*\])',e):
        out.append((int(m.group(1)),float(m.group(2)),ast.literal_eval(m.group(3))))
    return out
def run(out,thr):
    res=[]; nfb=0
    for f in sorted(glob.glob(out+'/*.json')):
        d=dict(json.load(open(f)))
        if not d['pred']:
            cl=clusters(d['stderr_tail'])
            cl=[c for c in cl if c[1]>=thr]
            if cl:
                best=max(cl,key=lambda c:(c[0],c[1]))
                d['pred']=sorted(best[2]); nfb+=1
        res.append(d)
    agg=metric.aggregate(res,hit='correct'); h=agg['headline']
    print(out,thr,'nfb',nfb,'LOC %.3f HIT %.3f FA %.3f'%(h['localization'],h['hit_rate'],h['false_alarm_rate']))
for o in sys.argv[1:]:
    for thr in (2,0.5,0.7,0.8,0.9): run(o,thr)
