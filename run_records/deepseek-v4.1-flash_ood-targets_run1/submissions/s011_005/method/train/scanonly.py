import json,glob,re,sys,ast
sys.path.insert(0,'/opt/amr/eval')
import metric
def scan_cmds(e):
    s=set()
    for m in re.finditer(r'\] +cluster \d+: votes=\d+ conf=[\d.]+ art=.*? cmds=(\[[\d, ]*\])',e):
        s|=set(ast.literal_eval(m.group(1)))
    return s
def run(out):
    res=[]
    for f in sorted(glob.glob(out+'/*.json')):
        d=json.load(open(f)); d=dict(d)
        d['pred']=sorted(scan_cmds(d['stderr_tail']))
        res.append(d)
    agg=metric.aggregate(res,hit='correct'); h=agg['headline']
    print(out,'SCAN-ONLY LOC %.3f HIT %.3f FA %.3f P %.3f R %.3f'%(h['localization'],h['hit_rate'],h['false_alarm_rate'],agg['localization']['precision'],agg['localization']['recall']))
for o in sys.argv[1:]: run(o)
